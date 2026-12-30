package wifi

import "log"

// THE RELOAD IS THE ONE PART OF A WIFI CHANGE THAT IS NOT PORTABLE, and the
// two bases need opposite mechanisms.
//
// Everything else in this package — the backup, the pending marker, the
// association/address/registration gates, the automatic restore, the
// crash-recovery at process start — is ALSA-free, Android-free and correct on
// both. What is not is the two steps in the middle that take wpa_supplicant
// off the old conf and put it on the new one:
//
//   - **FireOS** runs wpa_supplicant under the framework, so the only safe
//     lever is `svc wifi disable` / `enable`, and the conf must be written
//     with the radio DOWN: on disable, WifiStateMachine saves its in-memory
//     network list back over wpa_supplicant.conf, so a conf written while
//     WiFi is up is clobbered and the device silently rejoins the network it
//     was being moved off, with every gate passing (hardware, 2026-07-11).
//   - **emOS** has no framework and no `svc` on PATH at all. init starts the
//     supplicant itself and respawns it within one 5s turn of `net_main`
//     whenever it is gone, against whatever conf is there by then. So the
//     write comes first and the old process is retired for init to replace.
//
// **This fork used to do the emOS half the other way** — `wpa_cli disconnect`,
// `reconfigure`, `reassociate`, deliberately leaving the process alive,
// because killing the supplicant on a device whose only management path is
// that radio looked like removing the means of putting it back. The upstream
// sync of 2026-12-29 brought the retire-and-respawn version and it is the one
// kept, on this fork's own evidence: init is the supervisor, not the control
// socket — `net_main` respawns the supplicant unprompted and `wifi_undo`
// already SIGTERMs it to roll a change back — and `emos/device/em-wifi`, the
// emOS WiFi tool this project ships, has done exactly this (set the deinit
// flag, `killall wpa_supplicant`, wait for an address) all along. Two
// mechanisms for one job, disagreeing, was the real hazard.
//
// It also brings a fix the disconnect path never needed and could not have:
// the MT8163 driver reports WoWLAN as enabled, so hostap skips the deauth at
// deinit and leaves the old link and its PTK in the firmware, and the NEXT
// supplicant has its PTK refused for minutes. leaveOnDeinit sets the flag on
// the running process; composeConf writes it into the conf for every later
// one.
//
// **What makes this acceptable on a device managed over the radio is that the
// safety model is the proven part.** A wrong reload cannot strand it: the
// gates fail, the backup goes back through the same reload, and if even that
// leaves it without an address, `RecoverIfPending` restores the old conf at
// the next process start — which init reaches by rebooting. On emOS there is
// a second net below that one, in init itself: three minutes offline with the
// change still unconfirmed and `wifi_undo` puts the previous conf back
// (WIFI_UNDO_TURNS). The failure mode is a reboot, not an Echo on a network
// nobody can reach.
//
// Deliberately NOT done on emOS: touching dhcpcd. init starts it after
// association, and killing it to force a fresh lease rests on init respawning
// it — true for a service in its table and catastrophic if it is not, because
// the rollback would then also come up without an address. The existing
// client renews on its own or the IPv4 gate fails and rolls back, which is
// the safe direction.
//
// Both halves take their steps as parameters so the ORDER can be pinned by
// test on a host with no radio. The order is what a day on hardware bought,
// and it is the part a refactor would quietly lose.

// reloadAndroid writes the conf with the radio down and brings it back.
func reloadAndroid(content string, write func(string) error, down, up func() error) error {
	log.Println("[wifi] reloading via svc wifi")
	if err := down(); err != nil {
		return err
	}
	if err := write(content); err != nil {
		// Leave WiFi usable rather than down next to a bad conf.
		_ = up()
		return err
	}
	return up()
}

// reloadEmOS writes the conf first, then retires the supplicant for init.
//
// Write BEFORE retire, not after: init respawns within 5s and reads the conf
// as it finds it, so retiring first races the write and can bring the old
// network straight back up — the same clobber as FireOS, arrived at from the
// other side. A failed write therefore retires nothing, which leaves the
// device on the network it is already on.
func reloadEmOS(content string, write func(string) error, leave func(), retire func() error) error {
	log.Println("[wifi] reloading via init's supplicant supervisor")
	if err := write(content); err != nil {
		return err
	}
	leave()
	return retire()
}
