// One process per PCM stream. Claim ownership on the first frame, not during probing.
package main

import (
	"bytes"
	"io"
	"os"
	"os/exec"
	"strconv"
	"syscall"
	"time"
)

const dir = "/tmp/alicespotify-plum/"
const status = "/proc/asound/card0/pcm0p/sub0/status"

var self = strconv.Itoa(os.Getpid())

func event(s string) {
	f, e := os.OpenFile(dir+"pcm-events", os.O_APPEND|os.O_CREATE|os.O_WRONLY, 0600)
	if e != nil {
		return
	}
	defer f.Close()
	if i, e := f.Stat(); e == nil && i.Size() > 65536 {
		f.Truncate(0)
	}
	f.WriteString(strconv.FormatInt(time.Now().UnixMilli(), 10) + " " + self + " " + s + "\n")
}
func owner() bool { b, e := os.ReadFile(dir + "pcm-current"); return e == nil && string(b) == self }
func aliceSpeaking() bool {
	// The bridge sets this flag at wake-up, before native audio can start.
	b, e := os.ReadFile("/tmp/soloist_duck")
	return e == nil && len(b) == 64 && string(b[:4]) == "KUDS" && b[4] == 1
}
func running() bool {
	b, e := os.ReadFile(status)
	return e != nil || bytes.HasPrefix(b, []byte("state: RUNNING")) || bytes.HasPrefix(b, []byte("state: DRAINING"))
}
func users() int {
	b, e := os.ReadFile("/proc/sysvipc/shm")
	if e != nil {
		return 0
	}
	for _, l := range bytes.Split(b, []byte("\n")) {
		fields := bytes.Fields(l)
		if len(fields) > 6 && string(fields[0]) == "1024" {
			n, _ := strconv.Atoi(string(fields[6]))
			return n
		}
	}
	return 0
}

type output struct {
	cmd  *exec.Cmd
	pipe io.WriteCloser
}

func (s *output) interrupt() {
	if s.cmd != nil {
		s.cmd.Process.Signal(syscall.SIGTERM)
		s.close()
	}
}

func (s *output) close() {
	if s.cmd == nil {
		return
	}
	s.pipe.Close()
	done := make(chan error, 1)
	go func() { done <- s.cmd.Wait() }()
	select {
	case <-done:
	case <-time.After(300 * time.Millisecond):
		s.cmd.Process.Kill()
		<-done
	}
	s.cmd = nil
	event("released")
}
func (s *output) open() bool {
	cmd := exec.Command("/usr/bin/aplay", "-q", "-t", "raw", "-D", "speakers", "-f", "S16_LE", "-c", "2", "-r", "48000", "--buffer-time=80000")
	cmd.SysProcAttr = &syscall.SysProcAttr{Pdeathsig: syscall.SIGTERM}
	p, e := cmd.StdinPipe()
	if e != nil {
		return false
	}
	if f, ok := p.(*os.File); ok {
		syscall.Syscall(syscall.SYS_FCNTL, f.Fd(), 1031, 8192)
	}
	if cmd.Start() != nil {
		p.Close()
		return false
	}
	s.cmd = cmd
	s.pipe = p
	event("opened")
	return true
}
func main() {
	frames := make(chan []byte)
	go func() {
		defer close(frames)
		for {
			b := make([]byte, 3840)
			n, e := io.ReadFull(os.Stdin, b)
			if n > 0 {
				frames <- b[:n]
			}
			if e != nil {
				return
			}
		}
	}()
	first, ok := <-frames
	if !ok {
		return
	}
	lock, e := os.OpenFile(dir+"pcm-lock", os.O_CREATE|os.O_RDWR, 0600)
	if e != nil {
		return
	}
	defer lock.Close()
	tmp := dir + "pcm-claim-" + self
	if os.WriteFile(tmp, []byte(self), 0600) != nil || os.Rename(tmp, dir+"pcm-current") != nil {
		return
	}
	event("claim")
	var sink output
	defer sink.close()
	// Older streams are drained at sample rate but can never reclaim the speaker.
	ticker := time.NewTicker(40 * time.Millisecond)
	defer ticker.Stop()
	var nextCheck time.Time
	var attached int
	var retired bool
	var held bool
	var duckStart time.Time
	var duck bool
	check := func() {
		if retired {
			return
		}
		if !owner() {
			sink.interrupt()
			if held {
				syscall.Flock(int(lock.Fd()), syscall.LOCK_UN)
			}
			retired = true
			event("superseded")
			return
		}
		if !held {
			if syscall.Flock(int(lock.Fd()), syscall.LOCK_EX|syscall.LOCK_NB) != nil {
				return
			}
			held = true
		}
		if aliceSpeaking() {
			if duckStart.IsZero() {
				duckStart = time.Now()
			}
			duck = time.Since(duckStart) < 60*time.Second
		} else {
			duckStart = time.Time{}
			duck = false
		}
		if duck && sink.cmd != nil {
			sink.interrupt()
			event("voice")
			return
		}
		if sink.cmd != nil {
			n := users()
			if n > attached+1 {
				// Drop our writer before checking whether the other mixer client is actually playing.
				sink.interrupt()
				event("probe")
				nextCheck = time.Now().Add(80 * time.Millisecond)
			} else if n == 1 {
				attached = 0
			}
		}
	}
	check()
	for !held && !retired {
		<-ticker.C
		check()
	}
	for b := first; ; {
		if b != nil {
			if held && !retired && !duck && sink.cmd == nil && time.Now().After(nextCheck) {
				attached = users()
				if running() {
					nextCheck = time.Now().Add(100 * time.Millisecond)
				} else {
					if owner() && !sink.open() {
						nextCheck = time.Now().Add(time.Second)
					}
				}
			}
			if sink.cmd != nil {
				if _, e := sink.pipe.Write(b); e != nil {
					sink.close()
					event("output-error")
				}
			} else {
				time.Sleep(time.Duration(len(b)) * time.Second / 192000)
			}
		}
		select {
		case b, ok = <-frames:
			if !ok {
				return
			}
		case <-ticker.C:
			b = nil
			check()
		}
	}
}
