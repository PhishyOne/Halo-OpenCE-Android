"""Run the unchanged i386 engine without QEMU's loader occupying Halo's cache.

QEMU normally places its initial stack and shared libraries at 0x40000000,
overlapping CE's required 0x40440000 tag window. During loader startup only,
GDB supplies nonzero hints for otherwise address-agnostic mmap2 calls. No
game instruction or cache pointer is patched. Detach before executable entry.
"""
import argparse
from pathlib import Path
import socket
import struct
import subprocess
import time


def entry(path):
    data=Path(path).read_bytes()
    if data[:5]!=b'\x7fELF\x01':raise ValueError('Expected a 32-bit ELF')
    return struct.unpack_from('<I',data,24)[0]


def syscall_sites(path,base):
    data=Path(path).read_bytes();offset=struct.unpack_from('<I',data,28)[0]
    size,count=struct.unpack_from('<HH',data,42)
    result=[]
    for i in range(count):
        kind,file_offset,va,_,file_size,_,flags,_=struct.unpack_from('<8I',data,offset+i*size)
        if kind!=1 or not flags&1:continue
        for j in range(file_offset,file_offset+file_size-1):
            if data[j:j+2]==b'\xcd\x80':result.append(base+va+j-file_offset)
    return result


class Remote:
    def __init__(self,sock):self.sock=sock
    def read(self):
        while True:
            byte=self.sock.recv(1)
            if not byte:raise EOFError('QEMU GDB disconnected')
            if byte==b'$':break
        result=bytearray()
        while True:
            b=self.sock.recv(1)
            if b==b'#':break
            if not b:raise EOFError('QEMU GDB disconnected')
            result.extend(b)
        checksum=self.sock.recv(2)
        if int(checksum,16)!=sum(result)%256:raise ValueError('GDB checksum mismatch')
        self.sock.sendall(b'+');return result.decode()
    def command(self,data):
        raw=data.encode();self.sock.sendall(b'$'+raw+b'#'+f'{sum(raw)%256:02x}'.encode())
        return self.read()
    def registers(self):
        raw=bytes.fromhex(self.command('g'))
        return struct.unpack_from('<9I',raw)
    def breakpoint(self,address,add=True):
        answer=self.command(f'{"Z" if add else "z"}0,{address:x},1')
        if answer!='OK':raise RuntimeError('GDB breakpoint rejected: '+answer)


def launch(qemu,prefix,game,arguments,log,controller=None):
    with socket.socket() as available:
        available.bind(('127.0.0.1',0));port=available.getsockname()[1]
    libs=f'{prefix}/usr/lib/i386-linux-gnu:{game.parent}'
    command=[str(qemu),'-s',str(3*1024*1024),'-g',str(port),'-L',str(prefix),
             '-E','LD_LIBRARY_PATH='+libs,str(game),*arguments]
    process=subprocess.Popen(command,stdout=log,stderr=subprocess.STDOUT)
    try:
        deadline=time.monotonic()+5
        while True:
            try:sock=socket.create_connection(('127.0.0.1',port),timeout=.2);break
            except OSError:
                if process.poll() is not None or time.monotonic()>deadline:raise RuntimeError('QEMU GDB did not start')
                time.sleep(.02)
        with sock:
            sock.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1)
            sock.settimeout(30);remote=Remote(sock);remote.command('?')
            print('GDB attached to loader',flush=True)
            loader=prefix/'usr/lib/i386-linux-gnu/ld-linux.so.2'
            base=remote.registers()[8]-entry(loader)
            sites=syscall_sites(loader,base);program_entry=entry(game)
            print('Loader base',hex(base),'program entry',hex(program_entry),'syscall sites',len(sites),flush=True)
            for address in [*sites,program_entry]:remote.breakpoint(address)
            hint=0x50000000;hints=[]
            for _ in range(2000):
                reply=remote.command('c')
                if reply[:1] not in ('S','T'):raise RuntimeError('Loader stopped: '+reply)
                registers=remote.registers();pc=registers[8]
                if pc==program_entry:break
                if pc not in sites:raise RuntimeError('Unexpected loader stop: '+hex(pc))
                if registers[0]==192 and registers[3]==0:
                    # Register 3 is EBX, mmap2's optional address hint.
                    if hint>=0x78000000:raise RuntimeError('Loader mmap hint budget exhausted')
                    result=remote.command('P3='+struct.pack('<I',hint).hex())
                    if result!='OK':raise RuntimeError('GDB register write rejected')
                    hints.append(hex(hint));hint+=0x01000000
                remote.breakpoint(pc,False)
                remote.command('s');remote.breakpoint(pc)
            else:raise RuntimeError('Loader did not reach program entry')
            for address in [*sites,program_entry]:remote.breakpoint(address,False)
            print('Unchanged engine reached entry; loader mmap hints:',','.join(hints),flush=True)
            if controller is not None:
                controller(remote)
                return process
            # Keep the debugger attached without breakpoints until the bounded
            # test exits. QEMU user-mode detach can interrupt a pending syscall.
            reply=remote.command('c')
            print('Program result under GDB:',reply,flush=True)
            if reply[:1] in ('S','T'):
                registers=remote.registers();print('Stopped registers:',[hex(x) for x in registers],flush=True)
                print('Instruction:',remote.command(f'm{registers[8]:x},20'),flush=True)
                print('Stack:',remote.command(f'm{registers[4]:x},40'),flush=True)
                raise RuntimeError('Engine stopped on a signal: '+reply)
            if not reply.startswith('W00'):raise RuntimeError('Engine test failed: '+reply)
        return process
    except BaseException:
        process.kill();process.wait(timeout=5);raise


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--qemu',type=Path,required=True);p.add_argument('--prefix',type=Path,required=True)
    p.add_argument('--game',type=Path,required=True);p.add_argument('--log',type=Path,required=True)
    p.add_argument('arguments',nargs=argparse.REMAINDER);a=p.parse_args()
    args=a.arguments[1:] if a.arguments[:1]==['--'] else a.arguments
    with a.log.open('w') as log:
        process=launch(a.qemu.resolve(),a.prefix.resolve(),a.game.resolve(),args,log)
        raise SystemExit(process.wait())
