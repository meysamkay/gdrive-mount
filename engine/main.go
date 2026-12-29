package main

import (
	"encoding/json"
	_ "github.com/rclone/rclone/backend/alias"
	_ "github.com/rclone/rclone/backend/drive"
	_ "github.com/rclone/rclone/backend/local"
	"github.com/rclone/rclone/cmd"
	_ "github.com/rclone/rclone/cmd/about"
	_ "github.com/rclone/rclone/cmd/backend"
	_ "github.com/rclone/rclone/cmd/bisync"
	_ "github.com/rclone/rclone/cmd/mount"
	"github.com/rclone/rclone/fs/accounting"
	"github.com/rclone/rclone/fs/config"
	"io"
	"os"
	"path/filepath"
	"time"
)

func main() {
	if len(os.Args) > 1 && os.Args[1] == "--stdin-config" {
		os.Args = append([]string{os.Args[0], "--config", os.DevNull}, os.Args[2:]...)
		var fields map[string]string
		if config.SetConfigPath(os.DevNull) != nil || json.NewDecoder(io.LimitReader(os.Stdin, 1<<20)).Decode(&fields) != nil || fields["type"] == "" {
			os.Exit(2)
		}
		for key, value := range fields {
			config.FileSetValue("cloud", key, value)
		}
		_ = os.Stdin.Close()
	}
	go snapshot()
	cmd.Main()
}

// Export only aggregate counters. No control listener or file names.
func snapshot() {
	dir := os.Getenv("RUNTIME_DIRECTORY")
	if dir == "" {
		return
	}
	target := filepath.Join(dir, "metrics")
	var previous string
	for range time.Tick(time.Second) {
		s := accounting.GlobalStats()
		if s == nil {
			continue
		}
		data, _ := json.Marshal(map[string]int64{"bytes": s.GetBytes(), "total": s.GetBytesWithPending(), "errors": s.GetErrors(), "transfers": s.GetTransfers()})
		if string(data) != previous && os.WriteFile(target+".tmp", data, 0600) == nil && os.Rename(target+".tmp", target) == nil {
			previous = string(data)
		}
	}
}
