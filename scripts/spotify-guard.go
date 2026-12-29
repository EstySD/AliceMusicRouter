// Linux/arm64. Forward only redirected connections to the station's Hysteria SOCKS listener.
package main

import (
	"encoding/binary"
	"fmt"
	"io"
	"net"
	"os"
	"syscall"
	"time"
	"unsafe"
)

func dial(addr []byte) (net.Conn, error) {
	c, e := net.DialTimeout("tcp4", "127.0.0.1:28081", 2*time.Second)
	if e != nil {
		return nil, e
	}
	ok := false
	defer func() {
		if !ok {
			c.Close()
		}
	}()
	c.SetDeadline(time.Now().Add(8 * time.Second))
	var b [260]byte
	if _, e = c.Write([]byte{5, 1, 0}); e != nil {
		return nil, e
	}
	if _, e = io.ReadFull(c, b[:2]); e != nil || b[0] != 5 || b[1] != 0 {
		return nil, fmt.Errorf("SOCKS greeting")
	}
	if _, e = c.Write(append([]byte{5, 1, 0, 1}, addr...)); e != nil {
		return nil, e
	}
	if _, e = io.ReadFull(c, b[:4]); e != nil || b[0] != 5 || b[1] != 0 {
		return nil, fmt.Errorf("SOCKS connect")
	}
	n := 6
	switch b[3] {
	case 1:
	case 4:
		n = 18
	case 3:
		if _, e = io.ReadFull(c, b[:1]); e != nil {
			return nil, e
		}
		n = int(b[0]) + 2
	default:
		return nil, fmt.Errorf("address")
	}
	if _, e = io.ReadFull(c, b[:n]); e != nil {
		return nil, e
	}
	ok = true
	return c, nil
}

var dns = []byte{1, 1, 1, 1, 0, 53}

func resolve(p *net.UDPConn, a *net.UDPAddr, q []byte) {
	c, e := dial(dns)
	if e != nil {
		return
	}
	defer c.Close()
	if _, e = c.Write(binary.BigEndian.AppendUint16(nil, uint16(len(q)))); e != nil {
		return
	}
	if _, e = c.Write(q); e != nil {
		return
	}
	var size uint16
	if binary.Read(c, binary.BigEndian, &size) != nil || size < 12 || size > 4096 {
		return
	}
	r := make([]byte, size)
	if _, e = io.ReadFull(c, r); e == nil {
		p.WriteToUDP(r, a)
	}
}
func forward(c *net.TCPConn) {
	defer c.Close()
	raw, e := c.SyscallConn()
	if e != nil {
		return
	}
	var sa [16]byte
	size := uint32(len(sa))
	var errno syscall.Errno
	e = raw.Control(func(fd uintptr) {
		_, _, errno = syscall.Syscall6(syscall.SYS_GETSOCKOPT, fd, syscall.SOL_IP, 80, uintptr(unsafe.Pointer(&sa[0])), uintptr(unsafe.Pointer(&size)), 0)
	})
	if e != nil || errno != 0 || size != 16 {
		return
	}
	dst := append(sa[4:8:8], sa[2:4]...)
	if binary.BigEndian.Uint16(dst[4:]) == 53 {
		dst = dns
	} else if net.IP(dst[:4]).IsLoopback() {
		return
	}
	remote, e := dial(dst)
	if e != nil {
		return
	}
	defer remote.Close()
	remote.SetDeadline(time.Time{})
	go func() { io.Copy(remote, c); remote.(*net.TCPConn).CloseWrite() }()
	io.Copy(c, remote)
}
func main() {
	if len(os.Args) > 2 && os.Args[1] == "run" {
		if syscall.Setgid(42881) != nil || os.Getgid() != 42881 {
			os.Exit(1)
		}
		panic(syscall.Exec(os.Args[2], os.Args[2:], os.Environ()))
	}
	tcp, e := net.ListenTCP("tcp4", &net.TCPAddr{IP: net.IPv4(127, 0, 0, 1), Port: 28082})
	if e != nil {
		panic(e)
	}
	udp, e := net.ListenUDP("udp4", &net.UDPAddr{IP: net.IPv4(127, 0, 0, 1), Port: 28083})
	if e != nil {
		panic(e)
	}
	go func() {
		for {
			buf := make([]byte, 4096)
			n, a, e := udp.ReadFromUDP(buf)
			if e != nil {
				return
			}
			if n >= 12 {
				go resolve(udp, a, buf[:n])
			}
		}
	}()
	for {
		c, e := tcp.AcceptTCP()
		if e != nil {
			return
		}
		go forward(c)
	}
}
