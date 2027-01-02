#!/usr/bin/env python3
"""Minimal, loopback-only, offline protocol 778 (Spigot 26.4) test client.

Packet IDs/order and field codecs were checked against the user-provided
Spigot 26.4 jar's LoginProtocols, ConfigurationProtocols, GameProtocols and
the relevant packet STREAM_CODEC definitions. No account/authentication,
encryption, production connection, UUID trust, or gameplay is implemented.
Compression must be disabled IN THE TEMPORARY FIXTURE ONLY.
"""
import hashlib
import io
import select
import socket
import struct
import sys
import time
import uuid

USERNAME = "SkyskiTest"
INBOUND = "TG_TO_MC_264_测试".encode()
OUTBOUND = "MC_TO_TG_264_测试"
WRONG = b"WRONG_GROUP_264"

def varint(value):
    if not 0 <= value <= 0x7fffffff: raise ValueError("Invalid positive VarInt")
    out = bytearray()
    while value >= 128:
        out.append((value & 127) | 128); value >>= 7
    out.append(value)
    return bytes(out)

def read_varint(stream):
    result = 0
    for shift in range(0,35,7):
        b = stream.read(1)
        if not b: raise EOFError("connection ended")
        result |= (b[0] & 127) << shift
        if not b[0] & 128: return result
    raise ValueError("oversized VarInt")

def string(value):
    data = value.encode("utf-8")
    return varint(len(data)) + data

def frame(sock, packet, data=b""):
    payload = varint(packet) + data
    sock.sendall(varint(len(payload)) + payload)

def read_packet(stream):
    size = read_varint(stream)
    if not 0 < size <= 8 * 1024 * 1024: raise ValueError("invalid frame size")
    chunks=[]; remaining=size
    while remaining:
        chunk=stream.read(remaining)
        if not chunk: raise EOFError("truncated packet")
        chunks.append(chunk); remaining-=len(chunk)
    payload=b"".join(chunks)
    buf = io.BytesIO(payload)
    return read_varint(buf), buf.read()

def offline_uuid():
    return uuid.UUID(bytes=hashlib.md5(("OfflinePlayer:"+USERNAME).encode()).digest(),version=3)

def main(port):
    with socket.create_connection(("127.0.0.1",port),timeout=25) as sock, sock.makefile("rb",buffering=0) as stream:
        # 26.4 release protocol 778, handshake intent 2 = login.
        frame(sock,0,varint(778)+string("127.0.0.1")+struct.pack(">H",port)+varint(2))
        frame(sock,0,string(USERNAME)+offline_uuid().bytes)
        status = "login"; joined=False; received=0; send_at=None; done_at=None
        deadline=time.monotonic()+45
        while time.monotonic()<deadline:
            now=time.monotonic()
            if send_at is not None and now>=send_at:
                # unsigned chat with timestamp, salt, absent signature,
                # empty last-seen acknowledgement and checksum (empty=1).
                frame(sock,9,string(OUTBOUND)+struct.pack(">qq",int(time.time()*1000),0)+b"\x00"+varint(0)+b"\x00\x00\x00\x01")
                print("PLAYER_CHAT_SENT",flush=True);send_at=None
            if done_at is not None and now>=done_at:
                assert received==1
                print("CLIENT_DONE",flush=True);return
            if not select.select([sock],[],[],.1)[0]: continue
            packet,data=read_packet(stream)
            if status=="login":
                if packet==0: raise RuntimeError(f"login disconnected {data[:250]!r}")
                if packet in (1,3,6): raise RuntimeError(f"unexpected encryption/compression packet {packet}")
                if packet==2:
                    frame(sock,3);status="configuration"
            elif status=="configuration":
                if packet==2:raise RuntimeError(f"configuration disconnected {data[:250]!r}")
                if packet==15:frame(sock,7,varint(0))  # no locally cached packs
                if packet==4:frame(sock,4,data)
                if packet==5:frame(sock,5,data)
                if packet==3:
                    frame(sock,3);status="play"
            else:
                if packet==33:raise RuntimeError(f"play disconnected {data[:250]!r}")
                if packet==46:frame(sock,28,data)
                if packet==63:frame(sock,45,data)
                if packet==12:frame(sock,11,struct.pack(">f",8.0))
                if packet==74:
                    p=io.BytesIO(data);teleport=read_varint(p)
                    x,y,z,_,_,_,yaw,pitch=struct.unpack(">ddddddff",p.read(56))
                    frame(sock,0,varint(teleport)+struct.pack(">dddff",x,y,z,yaw,pitch))
                    if not joined:
                        frame(sock,44);joined=True
                        print("PLAYER_JOINED",flush=True);send_at=time.monotonic()+1.5
                if packet==125:
                    if WRONG in data:raise AssertionError("WRONG_GROUP_LEAK")
                    if INBOUND in data:
                        received+=1;print("PLAYER_RECEIVED_TG",received,flush=True)
                        done_at=time.monotonic()+2
        raise TimeoutError(f"client timeout state={status} joined={joined} received={received}")
if __name__=="__main__":
    main(int(sys.argv[1]))
