"""Qualification-only Python socket guard. Not an OS firewall."""
import socket,ipaddress
def allowed(host):
    if host in (None,"","localhost"):return True
    try:return ipaddress.ip_address(host.split("%")[0]).is_loopback
    except (ValueError,AttributeError):return False
def check(address):
    if isinstance(address,tuple) and not allowed(address[0]):raise OSError("qualification denies non-loopback network")
_connect=socket.socket.connect
_connect_ex=socket.socket.connect_ex
_getaddrinfo=socket.getaddrinfo
def connect(self,address):
    check(address);return _connect(self,address)
def connect_ex(self,address):
    check(address);return _connect_ex(self,address)
def getaddrinfo(host,*args,**kwargs):
    if not allowed(host):raise OSError("qualification denies external DNS")
    return _getaddrinfo(host,*args,**kwargs)
socket.socket.connect=connect
socket.socket.connect_ex=connect_ex
socket.getaddrinfo=getaddrinfo
