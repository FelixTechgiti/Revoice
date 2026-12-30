package mcast

import (
	"os"
	"path/filepath"
	"regexp"
	"strings"
	"testing"
)

// The mDNS prober is given no Repair, and that is a decision with a
// measurement behind it.
//
// Restarting the endpoints was once credited with re-joining the group and
// re-programming the chip's address filter as a side effect. The mechanism
// was disproved on 2026-10-12, and the evidence FOR it turned out to be the
// probe reading its own echo: 21 repairs and 45 shairport-sync restarts in
// one day on Studio, each dropping whatever AirPlay session was live, with
// not one packet from another host arriving in any of them.
//
// Prober still carries the machinery, deliberately — `Repair` is documented
// as optional, and the membership Watcher IS given the closure, because its
// fault is a different one that a fresh join does clear. So the whole
// decision is one field that cmd/server.go does not set, in a file that
// merges with upstream, and nothing held it: a sync adding `Repair:` back
// would restore those restarts with nothing going red.
//
// This guard lives here rather than beside the file it reads because CI runs
// `go test ./internal/... ./pkg/...` — cmd/ imports the hardware bindings
// behind `//go:build server` and is excluded on a host, so a test there
// never runs at all.
//
// It also answers the question in one second. On 2026-12-30 a session read
// `Prober.repair` and its call in `Tick`, concluded the repair was live, and
// filed an issue on it — without checking whether the closure was ever
// wired, which is the only thing that decides it.
func TestTheProberIsGivenNoRepair(t *testing.T) {
	src := proberBlock(t)
	for _, field := range []string{"Repair:", "Busy:", "RepairEvery:"} {
		if strings.Contains(src, field) {
			t.Errorf("cmd/server.go sets %s on the mDNS Prober — see this "+
				"test's comment; a repair restarts both endpoints and drops "+
				"any live AirPlay session, for a mechanism disproved on "+
				"2026-10-12", field)
		}
	}
}

// And the instrument itself stays wired, or the guard above passes over a
// prober that was deleted rather than one left as an instrument.
func TestTheProberStillSamplesForeignPacketsOnly(t *testing.T) {
	src := proberBlock(t)
	if !strings.Contains(src, "SocketSample(mdns.ForeignCount)") {
		t.Error("the prober no longer samples the group socket's foreign " +
			"count — three earlier instruments each measured something " +
			"nearer than the network, the last of them this device's own " +
			"announcements coming back through multicast loopback")
	}
	if !strings.Contains(src, "Active:") {
		t.Error("the prober lost its Active gate, so a device with both " +
			"endpoints off is probed on behalf of a feature nobody enabled")
	}
}

// proberBlock returns the `&mcast.Prober{...}` composite literal from
// cmd/server.go, comments stripped.
//
// Comments first, for this tree's recurring source-guard trap: the call site
// argues about `Repair` by name and at length, so a guard reading the raw
// file matches the paragraph explaining the rule rather than the code
// obeying it.
func proberBlock(t *testing.T) string {
	t.Helper()
	path := filepath.Join("..", "..", "cmd", "server.go")
	b, err := os.ReadFile(path)
	if err != nil {
		t.Fatalf("read %s: %v", path, err)
	}
	var code strings.Builder
	for _, line := range strings.Split(string(b), "\n") {
		if strings.HasPrefix(strings.TrimSpace(line), "//") {
			continue
		}
		code.WriteString(line)
		code.WriteByte('\n')
	}
	src := code.String()
	start := strings.Index(src, "&mcast.Prober{")
	if start < 0 {
		t.Fatal("cmd/server.go no longer constructs an mcast.Prober — if it " +
			"moved or was renamed, this guard follows it rather than being " +
			"deleted")
	}
	depth, end := 0, -1
	for i := start + len("&mcast.Prober"); i < len(src) && end < 0; i++ {
		switch src[i] {
		case '{':
			depth++
		case '}':
			depth--
			if depth == 0 {
				end = i
			}
		}
	}
	if end < 0 {
		t.Fatal("the mcast.Prober literal in cmd/server.go does not close")
	}
	block := src[start : end+1]
	// A block with no field at all would pass every check above vacuously.
	if !regexp.MustCompile(`\w+:`).MatchString(block) {
		t.Fatalf("the extracted Prober literal has no fields:\n%s", block)
	}
	return block
}
