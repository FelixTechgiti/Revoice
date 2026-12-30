package server

import (
	"os"
	"strings"
	"testing"
)

// The volume arc is the only thing that holds the ring back.
//
// Upstream suppresses every paint while muted, and then needs a `linkDown`
// term to let its own link pulse through that suppression — a rule with two
// halves that exist only because of each other. Mute does not paint the
// ring here (mute.go), so neither half does: nothing contends with the
// pulse, and the muted-and-disconnected case that used to show red instead
// of orange cannot arise.
//
// The 2026-12-29 sync restored upstream's three-argument version, shipped it
// in v2.71.0-fx.1, and this test came with it.

func TestOnlyTheVolumeArcHoldsTheRing(t *testing.T) {
	cases := []struct {
		name         string
		volumeActive bool
		want         bool
	}{
		{"idle", false, false},
		{"the volume arc holds the ring", true, true},
	}
	for _, c := range cases {
		if got := suppressPaint(c.volumeActive); got != c.want {
			t.Errorf("%s: suppressPaint(%v) = %v, want %v",
				c.name, c.volumeActive, got, c.want)
		}
	}
}

// The guard that has to stay: mute must not come back as a reason to hold a
// paint. A signature with a `muted` argument is the shape that would bring
// the red ring with it, so the arity is pinned rather than the behaviour
// alone — behaviour can be restored by a caller passing false.
func TestMuteIsNotAnArgumentToSuppressPaint(t *testing.T) {
	var f func(bool) bool = suppressPaint
	if f(true) != true || f(false) != false {
		t.Fatal("suppressPaint must take the volume arc alone")
	}
}

func TestLinkDownDefaultsToConnected(t *testing.T) {
	// A fresh Server must not start link-down: that would hand the ring away
	// from mute before any connection callback has run.
	s := &Server{}
	if s.LinkDown() {
		t.Fatal("a fresh Server must not start in link-down")
	}
	s.SetLinkDown(true)
	if !s.LinkDown() {
		t.Fatal("SetLinkDown(true) not recorded")
	}
	s.SetLinkDown(false)
	if s.LinkDown() {
		t.Fatal("SetLinkDown(false) not recorded — the ring would never go " +
			"back to the controller after a reconnect")
	}
}

// RestoreMuteRing is gone with the mute ring. It existed to repaint red on
// every reconnect, and it painted unconditionally until 2026-09-06, which
// put a red flash through the pending pulse of an unmuted device. There is
// nothing to restore now: the button LED is a GPIO and no ring paint can
// touch it.
func TestNothingRepaintsAMuteRingOnReconnect(t *testing.T) {
	src := readServerSource(t, "server.go")
	for _, gone := range []string{"RestoreMuteRing", "showMuteLEDs"} {
		if strings.Contains(src, gone) {
			t.Errorf("server.go still references %s — the mute ring is back", gone)
		}
	}
}

// readServerSource reads a file of this package, so a guard can assert what
// the code does NOT do. Comments are stripped first: the prose above argues
// about `showMuteLEDs` by name, and a guard that reads the raw file matches
// its own justification rather than the code obeying it — this tree's
// recurring source-guard trap.
func readServerSource(t *testing.T, name string) string {
	t.Helper()
	b, err := os.ReadFile(name)
	if err != nil {
		t.Fatalf("read %s: %v", name, err)
	}
	var out strings.Builder
	for _, line := range strings.Split(string(b), "\n") {
		if strings.HasPrefix(strings.TrimSpace(line), "//") {
			continue
		}
		out.WriteString(line)
		out.WriteByte('\n')
	}
	return out.String()
}
