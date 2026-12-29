package drive

import (
	"context"
	"errors"
	"fmt"
	"time"

	"github.com/rclone/rclone/fs"
	"github.com/rclone/rclone/fs/accounting"
	"github.com/rclone/rclone/fs/hash"
	v2 "google.golang.org/api/drive/v2"
	"google.golang.org/api/googleapi"
	"google.golang.org/api/option"
)

// GuardedUpload is for cached, regular-file writes. Never retry a failed
// precondition against a newly fetched version. VFS keeps failed writes dirty.
func (f *Fs) GuardedUpload(ctx context.Context, dst fs.Object, name string, src fs.Object) (out fs.Object, conflict bool, err error) {
	var update *v2.FilesUpdateCall
	if dst != nil {
		old, ok := dst.(*Object)
		if !ok || isShortcutID(old.id) {
			return nil, true, nil
		}
		svc, e := v2.NewService(ctx, option.WithHTTPClient(f.client))
		if e != nil {
			return nil, false, e
		}
		meta, e := svc.Files.Get(old.id).SupportsAllDrives(true).Context(ctx).Do()
		if e != nil {
			return nil, false, e
		}
		when, e := time.Parse(time.RFC3339Nano, meta.ModifiedDate)
		if e != nil || meta.Etag == "" || meta.Md5Checksum == "" {
			return nil, false, errors.New("missing Drive version metadata")
		}
		if meta.Md5Checksum != old.md5sum || !when.Equal(old.ModTime(ctx)) || (meta.Labels != nil && meta.Labels.Trashed) {
			return nil, true, nil
		}
		update = svc.Files.Update(old.id, &v2.File{ModifiedDate: src.ModTime(ctx).Format(timeFormatOut)}).SetModifiedDate(true).SupportsAllDrives(true).Context(ctx)
		update.Header().Set("If-Match", meta.Etag)
	}
	expected, e := src.Hash(ctx, hash.MD5)
	if e != nil || expected == "" {
		return nil, false, errors.New("cannot verify cached upload")
	}
	in, e := src.Open(ctx)
	if e != nil {
		return nil, false, e
	}
	transfer := accounting.Stats(ctx).NewTransfer(src, f)
	defer func() { transfer.Done(ctx, err) }()
	stream := transfer.Account(ctx, in)
	defer stream.Close()
	if update == nil {
		// Put would re-resolve the name and overwrite a concurrent creation.
		out, err = f.PutUnchecked(ctx, stream, fs.NewOverrideRemote(src, name))
	} else {
		// One conditional request. A separate resumable commit could lose the condition.
		saved, e := update.Media(stream, googleapi.ContentType(fs.MimeType(ctx, src)), googleapi.ChunkSize(0)).Do()
		if e != nil {
			var api *googleapi.Error
			if errors.As(e, &api) && api.Code == 412 {
				return nil, true, nil
			}
			return nil, false, fmt.Errorf("conditional write: %w", e)
		}
		if saved.Md5Checksum != expected {
			return nil, false, errors.New("unexpected content after conditional update")
		}
		info, e := f.getFile(ctx, saved.Id, partialFields)
		if e != nil {
			return nil, false, e
		}
		out, err = f.newObjectWithInfo(ctx, name, info)
	}
	if err != nil {
		return nil, false, err
	}
	actual, e := out.Hash(ctx, hash.MD5)
	if e != nil || actual != expected || out.Size() != src.Size() {
		return nil, false, errors.New("Drive content changed during upload")
	}
	return out, false, nil
}
