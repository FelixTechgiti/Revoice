package speaker

import (
	"testing"
	"time"
)

// The four numbers below are the cadence production actually runs at, and
// until now nothing checked them: pcm_speaker.go is `//go:build server`, so
// the only code that reads them cannot be compiled on a host, and staticcheck
// reports all four as unused for the same reason. Every one is argued for at
// length where it is declared and none of those arguments was enforceable.
//
// What is pinned here is the RELATIONSHIP each argument rests on, not the
// literal, so a deliberate change that keeps the shape passes and one that
// quietly loses the shape does not.

func TestTheNudgeIsRationedAgainstThePoll(t *testing.T) {
	// "Every poll would spawn fifty processes across the window for a service
	// that takes about a second to die and come back." The ration only means
	// anything while the nudge interval is a multiple of the poll, and well
	// above it.
	if nudgeInterval <= pcmPollInterval {
		t.Fatalf("nudge every %s against a %s poll — that is a nudge per poll",
			nudgeInterval, pcmPollInterval)
	}
	if per := nudgeInterval / pcmPollInterval; per < 5 {
		t.Errorf("only %d polls per nudge (%s / %s); the ration was sized at 10",
			per, nudgeInterval, pcmPollInterval)
	}
}

func TestTheWholeNudgeBudgetFitsInsideAnOrdinaryWait(t *testing.T) {
	// maxNudges is "what the original ten-second window already spent", so the
	// four asks have to land inside a wait of that order. A nudge interval
	// grown past it would spend the budget on a window nobody waits that long
	// for, and mediaserver's one-to-two-second restart would stop being asked
	// a second time at all.
	spent := time.Duration(maxNudges) * nudgeInterval
	if spent > 10*time.Second {
		t.Errorf("%d nudges at %s each need %s — longer than the 10s window "+
			"the budget was sized against", maxNudges, nudgeInterval, spent)
	}
}

func TestTheOpenRetryBacksOffToAHeartbeat(t *testing.T) {
	// The two cases look identical from here: mediaserver restarting after an
	// OTA lets go within seconds, and mediaserver holding the speaker because
	// a plug is in the jack never lets go at all. The first interval serves
	// the recoverable case, the ceiling keeps the other from spending a
	// fork/exec pair and a codec probe every few seconds for the life of the
	// process.
	if speakerRetryInterval < time.Second {
		t.Errorf("first retry after %s — that is a busy loop against an "+
			"Android service being restarted by init", speakerRetryInterval)
	}
	if speakerRetryMax <= speakerRetryInterval {
		t.Fatalf("ceiling %s is not above the first interval %s — nothing "+
			"backs off", speakerRetryMax, speakerRetryInterval)
	}
	if speakerRetryMax > 5*time.Minute {
		t.Errorf("ceiling %s — a device that gets its speaker back would wait "+
			"that long to notice", speakerRetryMax)
	}
}

func TestTheRecoverableCaseIsOverBeforeTheBackoffGrows(t *testing.T) {
	// mediaserver comes back in seconds, so the doubling must still be near
	// the first interval for the first few attempts. Counting the attempts the
	// backoff allows inside half a minute is what says so; a first interval
	// raised toward the ceiling would pass every check above and leave the
	// recoverable case waiting a minute for its second try.
	var elapsed time.Duration
	attempts := 0
	for d := speakerRetryInterval; elapsed < 30*time.Second; d = nextDelay(d, speakerRetryMax) {
		elapsed += d
		attempts++
	}
	if attempts < 4 {
		t.Errorf("only %d retries in the first 30s (from %s, ceiling %s); the "+
			"OTA case lets go within seconds and needs several",
			attempts, speakerRetryInterval, speakerRetryMax)
	}
}

func TestTheBackoffReachesTheCeilingAndStaysThere(t *testing.T) {
	d := speakerRetryInterval
	for i := 0; i < 64; i++ {
		d = nextDelay(d, speakerRetryMax)
	}
	if d != speakerRetryMax {
		t.Fatalf("after 64 doublings the delay is %s, want the ceiling %s",
			d, speakerRetryMax)
	}
}
