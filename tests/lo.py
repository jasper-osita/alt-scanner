"""Switches the loopback on in a fresh network (unshare -n), then runs the command: every suite gets its own port 8765 (runpar.sh)."""
import fcntl, os, socket, struct, sys
s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); fcntl.ioctl(s, 0x8914, struct.pack("16sh", b"lo", 0x1 | 0x40)); s.close()
os.execvp(sys.argv[1], sys.argv[1:])
