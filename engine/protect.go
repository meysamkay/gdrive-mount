package vfscache

import (
	"context"
	"crypto/rand"
	"encoding/hex"
	"errors"
	"github.com/rclone/rclone/fs"
	"github.com/rclone/rclone/fs/operations"
	"os"
	"path"
	"time"
)

// Re-read metadata at writeback. A stale local edit must not overwrite
// the newer remote file. Failure to check leaves the cached write dirty.
func protectedCopy(ctx context.Context, remote fs.Fs, name, baseline string, src fs.Object) (fs.Object, bool, error) {
	current, err := remote.NewObject(ctx, name)
	if errors.Is(err, fs.ErrorObjectNotFound) {
		// With no existing destination we can restore the local data.
		current = nil
	} else if err != nil {
		return nil, false, err
	}
	guard, guarded := remote.(interface {
		GuardedUpload(context.Context, fs.Object, string, fs.Object) (fs.Object, bool, error)
	})
	mismatch := current != nil && fs.Fingerprint(ctx, current, false) != baseline
	if guarded && !mismatch {
		obj, changed, e := guard.GuardedUpload(ctx, current, name, src)
		if e != nil || !changed {
			return obj, false, e
		}
		current, e = remote.NewObject(ctx, name)
		if e != nil {
			return nil, false, e
		}
		mismatch = true
	}
	if mismatch {
		var id [6]byte
		if _, err = rand.Read(id[:]); err != nil {
			return nil, false, err
		}
		base := path.Base(name)
		ext := path.Ext(base)
		if len(ext) > 24 {
			ext = ""
		}
		stem := []rune(base[:len(base)-len(ext)])
		if len(stem) > 40 {
			stem = stem[:40]
		}
		sibling := path.Join(path.Dir(name), string(stem)+" (local conflict "+time.Now().UTC().Format("20060102-150405")+"-"+hex.EncodeToString(id[:])+")"+ext)
		if guarded {
			_, _, err = guard.GuardedUpload(ctx, nil, sibling, src)
		} else {
			_, err = operations.Copy(ctx, remote, nil, sibling, src)
		}
		if err == nil {
			if dir := os.Getenv("RUNTIME_DIRECTORY"); dir != "" {
				_ = os.WriteFile(path.Join(dir, "conflict"), []byte(time.Now().UTC().Format(time.RFC3339Nano)), 0600)
			}
		}
		return current, true, err
	}
	obj, err := operations.Copy(ctx, remote, current, name, src)
	return obj, false, err
}
