package wifi

import (
	"errors"
	"strings"
	"testing"
)

// ── FireOS: the order that cost a day on hardware ───────────────────────────

func TestTheConfIsWrittenWhileTheRadioIsDown(t *testing.T) {
	// WifiStateMachine saves its in-memory network list back over
	// wpa_supplicant.conf as it goes down, so a conf written first is lost
	// and the device silently rejoins the OLD network — with every gate
	// passing, because the gates were written before that was known.
	var calls []string
	var wroteAt []string
	err := reloadAndroid("net",
		func(string) error { wroteAt = append(wroteAt, strings.Join(calls, ",")); return nil },
		func() error { calls = append(calls, "down"); return nil },
		func() error { calls = append(calls, "up"); return nil })
	if err != nil {
		t.Fatal(err)
	}
	if len(wroteAt) != 1 || wroteAt[0] != "down" {
		t.Fatalf("the conf was written in state %v, want after down only", wroteAt)
	}
	if strings.Join(calls, ",") != "down,up" {
		t.Fatalf("sequence was %v, want down then up", calls)
	}
}

func TestARadioThatWillNotGoDownIsNotWrittenOver(t *testing.T) {
	written := false
	err := reloadAndroid("net",
		func(string) error { written = true; return nil },
		func() error { return errors.New("did not go down") },
		func() error { return nil })
	if err == nil {
		t.Fatal("a failed down reported success")
	}
	if written {
		t.Fatal("wrote the conf anyway — on FireOS that write is the one that gets clobbered")
	}
}

func TestAFailedWriteLeavesTheRadioUsable(t *testing.T) {
	// Down next to a bad conf is a device off the network with nothing
	// scheduled to put it back.
	var calls []string
	err := reloadAndroid("net",
		func(string) error { return errors.New("read-only fs") },
		func() error { calls = append(calls, "down"); return nil },
		func() error { calls = append(calls, "up"); return nil })
	if err == nil {
		t.Fatal("a failed write reported success")
	}
	if strings.Join(calls, ",") != "down,up" {
		t.Fatalf("sequence was %v — the radio was left down", calls)
	}
}

// ── emOS: init is the supervisor, so the order is the other way round ───────

func TestEmOSWritesTheConfBeforeRetiringTheSupplicant(t *testing.T) {
	// init respawns within one 5s turn and reads the conf as it finds it, so
	// retiring first races the write and can bring the OLD network straight
	// back up.
	var calls []string
	err := reloadEmOS("net",
		func(string) error { calls = append(calls, "write"); return nil },
		func() { calls = append(calls, "leave") },
		func() error { calls = append(calls, "retire"); return nil })
	if err != nil {
		t.Fatal(err)
	}
	if strings.Join(calls, ",") != "write,leave,retire" {
		t.Fatalf("sequence was %v, want write then leave then retire", calls)
	}
}

func TestEmOSRetiresNothingWhenTheConfCouldNotBeWritten(t *testing.T) {
	// Nothing was changed, so the device stays on the network it is on.
	// Retiring anyway would drop a working link for no new conf.
	retired := false
	err := reloadEmOS("net",
		func(string) error { return errors.New("read-only fs") },
		func() { t.Fatal("set the deinit flag for a conf that was never written") },
		func() error { retired = true; return nil })
	if err == nil {
		t.Fatal("a failed write reported success")
	}
	if retired {
		t.Fatal("retired the supplicant after a failed write")
	}
}

func TestEmOSClearsTheStaleKeyBeforeTheSupplicantExits(t *testing.T) {
	// The MT8163 driver reports WoWLAN as enabled, so hostap skips the deauth
	// at deinit and leaves the old link and its PTK in the firmware; the next
	// supplicant's PTK is then refused for minutes. Setting the flag after
	// the process is gone reaches nobody.
	var calls []string
	if err := reloadEmOS("net",
		func(string) error { return nil },
		func() { calls = append(calls, "leave") },
		func() error { calls = append(calls, "retire"); return nil }); err != nil {
		t.Fatal(err)
	}
	if len(calls) != 2 || calls[0] != "leave" {
		t.Fatalf("order was %v, want the deinit flag set before the retire", calls)
	}
}

func TestAFailingRetireIsReportedRatherThanAssumedFine(t *testing.T) {
	err := reloadEmOS("net",
		func(string) error { return nil },
		func() {},
		func() error { return errors.New("read /proc: permission denied") })
	if err == nil {
		t.Fatal("a retire that could not run reported success")
	}
}
