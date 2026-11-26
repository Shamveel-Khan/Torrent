-- p2pswarm.lua: Wireshark Lua dissector for the P2P Swarm wire protocol on TCP 6881
-- Install: Edit -> Preferences -> Protocols -> Lua, or run with --lua-script flag.
-- Or place in Wireshark's personal Lua plugins folder and restart.
-- Usage: Set the display filter to "p2pswarm" after loading.

local p2pswarm = Proto("p2pswarm", "P2P Swarm Protocol")

local msg_types = {
  [0] = "HANDSHAKE",
  [1] = "BITFIELD",
  [2] = "REQUEST",
  [3] = "PIECE",
  [4] = "HAVE",
  [5] = "CHOKE",
  [6] = "UNCHOKE",
}

local f_length = ProtoField.uint32("p2pswarm.length", "Frame Length", base.DEC)
local f_type   = ProtoField.uint8("p2pswarm.type", "Message Type", base.HEX, msg_types)
local f_pstr   = ProtoField.string("p2pswarm.pstr", "Protocol String")
local f_fileid = ProtoField.bytes("p2pswarm.file_id", "File ID (SHA-256)")
local f_peerid = ProtoField.string("p2pswarm.peer_id", "Peer ID")
local f_index  = ProtoField.uint32("p2pswarm.index", "Chunk Index", base.DEC)
local f_data   = ProtoField.bytes("p2pswarm.payload", "Payload")

p2pswarm.fields = { f_length, f_type, f_pstr, f_fileid, f_peerid, f_index, f_data }

local function dissect_message(tvb, pinfo, tree, offset)
  if tvb:len() - offset < 4 then return -1 end
  local len_val = tvb(offset, 4):uint()
  if len_val == 0 then
    local subtree = tree:add(p2pswarm, tvb(offset, 4), "P2P Swarm: Keep-Alive")
    subtree:add(f_length, tvb(offset, 4))
    pinfo.cols.info:append(" [KEEPALIVE]")
    return offset + 4
  end
  if tvb:len() - offset < 4 + len_val then return -1 end

  local mtype = tvb(offset + 4, 1):uint()
  local typename = msg_types[mtype] or string.format("UNKNOWN(%d)", mtype)
  local subtree = tree:add(p2pswarm, tvb(offset, 4 + len_val), "P2P Swarm: " .. typename)
  subtree:add(f_length, tvb(offset, 4))
  subtree:add(f_type, tvb(offset + 4, 1))
  pinfo.cols.info:append(" [" .. typename .. "]")

  local pay_off = offset + 5
  local pay_len = len_val - 1

  if mtype == 0 and pay_len >= 61 then  -- HANDSHAKE
    subtree:add(f_pstr,   tvb(pay_off, 9))
    subtree:add(f_fileid, tvb(pay_off + 9, 32))
    subtree:add(f_peerid, tvb(pay_off + 41, 20))
  elseif mtype == 2 or mtype == 3 or mtype == 4 then  -- REQUEST, PIECE, HAVE
    if pay_len >= 4 then
      subtree:add(f_index, tvb(pay_off, 4))
    end
    if mtype == 3 and pay_len > 4 then
      subtree:add(f_data, tvb(pay_off + 4, pay_len - 4))
    end
  elseif pay_len > 0 then
    subtree:add(f_data, tvb(pay_off, pay_len))
  end

  return offset + 4 + len_val
end

function p2pswarm.dissector(tvb, pinfo, tree)
  pinfo.cols.protocol:set("P2PSWARM")
  pinfo.cols.info:set("")
  local offset = 0
  while offset < tvb:len() do
    local next_off = dissect_message(tvb, pinfo, tree, offset)
    if next_off < 0 then
      -- Need more data (TCP reassembly)
      pinfo.desegment_offset = offset
      pinfo.desegment_len = DESEGMENT_ONE_MORE_SEGMENT
      return
    end
    offset = next_off
  end
end

-- Register on TCP port 6881 (can also use "Decode As" in Wireshark)
local tcp_port = DissectorTable.get("tcp.port")
tcp_port:add(6881, p2pswarm)
