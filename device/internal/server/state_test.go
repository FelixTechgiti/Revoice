package server

import (
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestDeviceStateRoundtrip(t *testing.T) {
	path := filepath.Join(t.TempDir(), "etc", "state.json")

	// Missing file → not ok.
	if _, ok := loadDeviceState(path); ok {
		t.Fatal("expected ok=false for missing file")
	}

	// Save creates parent dirs and persists the muted flag.
	saveDeviceState(path, deviceState{Muted: true})
	st, ok := loadDeviceState(path)
	if !ok || !st.Muted {
		t.Fatalf("roundtrip failed: ok=%v st=%+v", ok, st)
	}

	saveDeviceState(path, deviceState{Muted: false})
	st, ok = loadDeviceState(path)
	if !ok || st.Muted {
		t.Fatalf("overwrite failed: ok=%v st=%+v", ok, st)
	}

	// Corrupt file → not ok, no panic.
	if err := os.WriteFile(path, []byte("{truncated"), 0o644); err != nil {
		t.Fatal(err)
	}
	if _, ok := loadDeviceState(path); ok {
		t.Fatal("expected ok=false for corrupt file")
	}
}

// The mute state file moved with the 2026-09-10 rename, and a device
// provisioned as EchoMuse still has it in the old directory. statePath is the
// current one and migrates the file on the next write; stateReadPath also
// looks where the old name left it.
//
// Reading only the current path boots such a device UNMUTED, with no error
// and nothing in the log — the microphone somebody switched off comes back on
// by itself. That is what the 2026-12-29 upstream sync did here, and no test
// in this package noticed, because every one of them passes its own path in.
// So the guard is on the CALL SITE: the behaviour under test is which of two
// correct functions the one real caller picked.
func TestTheRestoreReadsThePreRenameDirectoryToo(t *testing.T) {
	src, err := os.ReadFile("server.go")
	if err != nil {
		t.Fatalf("cannot read server.go: %v", err)
	}
	s := string(src)
	if !strings.Contains(s, "loadDeviceState(stateReadPath())") {
		t.Error("the mute restore no longer reads through stateReadPath — a device " +
			"provisioned under the old name boots unmuted")
	}
	if strings.Contains(s, "loadDeviceState(statePath)") {
		t.Error("the mute restore reads statePath, which skips the pre-rename directory")
	}
	// The write stays on the current path: a write is what migrates the file.
	if !strings.Contains(s, "saveDeviceState(statePath,") {
		t.Error("the mute persist no longer writes statePath — nothing migrates the file")
	}
}
