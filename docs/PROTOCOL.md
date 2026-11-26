# P2P Swarm Protocol Reference

Generated from `IMPLEMENTATION_PLAN.md` Section 6.3.

## Framing

```
[4 bytes big-endian length][1 byte type][payload]
```

- **length** = 1 + len(payload)  (the type byte is counted)
- **length = 0** → Keep-Alive (no type byte or payload)
- Frames larger than `chunk_size + 64` bytes are rejected (ProtocolError → close connection)

## Message Types

| Code | Name | Payload |
|------|------|---------|
| 0 | HANDSHAKE | `P2PSWARM1` (9 B, ASCII) + `file_id` (32 B, raw SHA-256) + `peer_id` (20 B, ASCII padded) |
| 1 | BITFIELD | Packed bits, MSB-first, `ceil(num_chunks/8)` bytes |
| 2 | REQUEST | `!I index` (4 B big-endian) |
| 3 | PIECE | `!I index` (4 B) + chunk data |
| 4 | HAVE | `!I index` (4 B big-endian) |
| 5 | CHOKE | *(empty payload, optional)* |
| 6 | UNCHOKE | *(empty payload, optional)* |

## Connection Startup Sequence

```
Both sides send HANDSHAKE immediately on connect.
Each verifies pstr == "P2PSWARM1" and file_id matches.
On mismatch → close connection immediately.
Then each sends BITFIELD (all zeros if leecher with no pieces).
```

## Wireshark Dissector

Load `tools/p2pswarm.lua` via **Tools → Wireshark Lua Scripts** or use
`wireshark --lua-script tools/p2pswarm.lua`. The dissector auto-registers on TCP 6881.
Alternatively use **Analyze → Decode As → p2pswarm** on port 6881.

**Useful display filters:**
- `p2pswarm` — all decoded P2P Swarm frames
- `p2pswarm.type == 0` — HANDSHAKE frames
- `p2pswarm.type == 3` — PIECE transfers
- `tcp.port == 5000` — Tracker HTTP announce traffic
