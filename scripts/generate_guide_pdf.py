#!/usr/bin/env python3
"""Generate a comprehensive, beautifully styled PDF guide for the P2P Swarm system."""

import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
HTML_PATH = REPO_ROOT / "docs" / "system_guide.html"
PDF_PATH = REPO_ROOT / "P2P_Swarm_System_Guide.pdf"
DOCS_PDF_PATH = REPO_ROOT / "docs" / "P2P_Swarm_System_Guide.pdf"

HTML_CONTENT = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>P2P Swarm System &amp; Architecture Guide</title>
  <style>
    @page {
      size: A4;
      margin: 16mm 14mm 16mm 14mm;
      @bottom-right {
        content: counter(page);
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
        font-size: 9pt;
        color: #64748b;
      }
    }

    * { box-sizing: border-box; }
    
    body {
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
      color: #1e293b;
      line-height: 1.55;
      font-size: 10pt;
      margin: 0;
      padding: 0;
      background: #ffffff;
    }

    /* Header Cover Strip */
    .header-banner {
      border-bottom: 2px solid #0f172a;
      padding-bottom: 12px;
      margin-bottom: 20px;
    }
    .project-tag {
      font-family: "JetBrains Mono", Consolas, monospace;
      font-size: 8.5pt;
      font-weight: 700;
      color: #0284c7;
      text-transform: uppercase;
      letter-spacing: 0.08em;
    }
    h1.doc-title {
      font-size: 24pt;
      font-weight: 800;
      color: #0f172a;
      margin: 4px 0 6px 0;
      line-height: 1.15;
    }
    .doc-subtitle {
      font-size: 11pt;
      color: #475569;
      margin: 0 0 8px 0;
    }
    .meta-bar {
      display: flex;
      gap: 18px;
      font-size: 8.5pt;
      color: #64748b;
      border-top: 1px dashed #cbd5e1;
      padding-top: 6px;
      margin-top: 6px;
    }
    .meta-bar span strong { color: #1e293b; }

    /* Headings */
    h2 {
      font-size: 14pt;
      color: #0f172a;
      border-bottom: 1.5px solid #e2e8f0;
      padding-bottom: 4px;
      margin-top: 24px;
      margin-bottom: 10px;
      page-break-after: avoid;
    }
    h3 {
      font-size: 11.5pt;
      color: #0369a1;
      margin-top: 14px;
      margin-bottom: 6px;
      page-break-after: avoid;
    }

    p { margin: 0 0 8px 0; }

    /* Concept Callouts */
    .callout {
      background: #f8fafc;
      border-left: 4px solid #0284c7;
      padding: 10px 14px;
      border-radius: 0 6px 6px 0;
      margin: 10px 0;
      font-size: 9.5pt;
      page-break-inside: avoid;
    }
    .callout.green {
      border-left-color: #16a34a;
      background: #f0fdf4;
    }
    .callout.amber {
      border-left-color: #d97706;
      background: #fffbeb;
    }
    .callout-title {
      font-weight: 700;
      color: #0f172a;
      margin-bottom: 3px;
      font-size: 10pt;
    }

    /* Grid & Cards */
    .grid-2 {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 12px;
      margin: 10px 0;
      page-break-inside: avoid;
    }
    .grid-3 {
      display: grid;
      grid-template-columns: 1fr 1fr 1fr;
      gap: 10px;
      margin: 10px 0;
      page-break-inside: avoid;
    }
    .card {
      border: 1px solid #e2e8f0;
      border-radius: 6px;
      padding: 10px 12px;
      background: #ffffff;
      box-shadow: 0 1px 3px rgba(0,0,0,0.03);
    }
    .card-head {
      font-weight: 700;
      font-size: 10pt;
      color: #0f172a;
      margin-bottom: 4px;
      display: flex;
      justify-content: space-between;
      align-items: center;
    }

    /* Badges */
    .badge {
      display: inline-block;
      font-size: 7.5pt;
      font-weight: 700;
      padding: 2px 6px;
      border-radius: 4px;
      text-transform: uppercase;
      letter-spacing: 0.04em;
      font-family: "JetBrains Mono", Consolas, monospace;
    }
    .badge-blue { background: #e0f2fe; color: #0369a1; }
    .badge-green { background: #dcfce7; color: #15803d; }
    .badge-amber { background: #fef3c7; color: #b45309; }
    .badge-purple { background: #f3e8ff; color: #7e22ce; }

    /* Tables */
    table {
      width: 100%;
      border-collapse: collapse;
      font-size: 9pt;
      margin: 10px 0;
      page-break-inside: avoid;
    }
    th, td {
      border: 1px solid #cbd5e1;
      padding: 6px 8px;
      text-align: left;
      vertical-align: top;
    }
    th {
      background: #f1f5f9;
      color: #0f172a;
      font-weight: 700;
    }
    tr:nth-child(even) td {
      background: #f8fafc;
    }

    /* Code & Mono */
    code, pre {
      font-family: "JetBrains Mono", Consolas, monospace;
    }
    code {
      background: #f1f5f9;
      padding: 1px 4px;
      border-radius: 3px;
      font-size: 8.5pt;
      color: #0f172a;
      border: 1px solid #e2e8f0;
    }
    pre {
      background: #0f172a;
      color: #f8fafc;
      padding: 8px 12px;
      border-radius: 6px;
      font-size: 8.5pt;
      line-height: 1.45;
      overflow-x: auto;
      margin: 8px 0;
      page-break-inside: avoid;
    }

    .page-break {
      page-break-before: always;
    }

    ul, ol {
      margin: 4px 0 8px 0;
      padding-left: 20px;
    }
    li {
      margin-bottom: 3px;
    }

    /* Diagram Block */
    .diagram-box {
      border: 1.5px solid #cbd5e1;
      background: #f8fafc;
      border-radius: 6px;
      padding: 10px;
      font-family: "JetBrains Mono", Consolas, monospace;
      font-size: 8.5pt;
      line-height: 1.4;
      white-space: pre;
      margin: 10px 0;
      color: #1e293b;
      page-break-inside: avoid;
    }
  </style>
</head>
<body>

  <!-- HEADER / TITLE -->
  <div class="header-banner">
    <div class="project-tag">CS3001 Computer Networks · FAST-NUCES Karachi</div>
    <h1 class="doc-title">P2P Swarm System Guide</h1>
    <div class="doc-subtitle">A Plain-English Architectural &amp; Operational Manual for the BitTorrent-Style Swarm Engine</div>
    <div class="meta-bar">
      <span><strong>Team:</strong> Shamveel Khan (24K-0962) &amp; Lucky Kumar (24K-0932)</span>
      <span><strong>Language:</strong> Python 3.11+ (AsyncIO + Flask + D3/Plotly)</span>
      <span><strong>Status:</strong> Completed &amp; Fully Verified</span>
    </div>
  </div>

  <!-- SECTION 1: WHAT IS THIS SYSTEM? -->
  <h2>1. What Is This System? (Executive Summary)</h2>
  <p>
    In traditional <strong>Client-Server (HTTP)</strong> downloads, if 100 people want to download a 1 GB file, the central server must upload 100 GB of data. The server's upload pipe immediately chokes, creating an agonizingly slow bottleneck.
  </p>
  <p>
    This project is a <strong>BitTorrent-style Peer-to-Peer (P2P) File Distribution Swarm</strong>. Instead of everyone downloading everything from one server, peers who have downloaded small pieces of the file <em>immediately upload those pieces to each other</em>.
  </p>

  <div class="callout green">
    <div class="callout-title">💡 The Intuitive Classroom Analogy</div>
    Imagine a teacher with a 40-page packet of notes and 20 students. In Client-Server, the teacher would have to photocopy all 40 pages 20 times by themselves (800 copies). In P2P, the teacher hands Page 1 to Student A, Page 2 to Student B, Page 3 to Student C... then the students photocopy and pass their pages to each other! The teacher barely does any work, and everyone finishes in a fraction of the time.
  </div>

  <div class="grid-2">
    <div class="card">
      <div class="card-head">
        <span>Client-Server Scaling</span>
        <span class="badge badge-amber">Linear O(N)</span>
      </div>
      <p>Total distribution time grows directly with the number of leechers: <code>D_cs = (N × F) / u_s</code>. Doubling the users doubles the total wait time.</p>
    </div>
    <div class="card">
      <div class="card-head">
        <span>P2P Swarm Scaling</span>
        <span class="badge badge-green">Self-Scaling</span>
      </div>
      <p>As more leechers join, total swarm upload capacity multiplies: <code>D_p2p = max(F/u_s, (N × F)/(u_s + N × u_i))</code>. Time flattens out.</p>
    </div>
  </div>

  <!-- SECTION 2: ROLES & CORE CONCEPTS -->
  <h2>2. The Core Actors in the Swarm</h2>
  <p>Every node running in this system has a specific, well-defined role:</p>

  <div class="grid-3">
    <div class="card">
      <div class="card-head">
        <span>1. Tracker</span>
        <span class="badge badge-purple">:5000</span>
      </div>
      <p><strong>The Address Book.</strong> An HTTP service that maintains a list of who is currently in the swarm. When peers start, they "announce" themselves to the tracker and receive back a list of active neighbor IPs and ports. <em>The tracker never touches file data!</em></p>
    </div>
    <div class="card">
      <div class="card-head">
        <span>2. Seed</span>
        <span class="badge badge-green">:6881</span>
      </div>
      <p><strong>The Original Publisher.</strong> A node that possesses 100% of the file chunks from the start. Its job is to seed pieces into the swarm until the peers can sustain themselves, after which its share of total upload drops drastically.</p>
    </div>
    <div class="card">
      <div class="card-head">
        <span>3. Leechers</span>
        <span class="badge badge-blue">L1 – L16</span>
      </div>
      <p><strong>The Consumers &amp; Helpers.</strong> Nodes that start with 0% of the file. As soon as a leecher verifies even one 256 KiB chunk, it becomes an uploader for that chunk, serving neighbors while continuing to fetch missing ones.</p>
    </div>
  </div>

  <!-- SECTION 3: CHUNKS, MANIFEST & PROTOCOL -->
  <h2>3. Slicing the File: Chunks &amp; Manifest</h2>
  <p>Files are not sent as one giant blob. Instead, they are sliced into manageable, cryptographically verified pieces:</p>
  <ul>
    <li><strong>Chunk Size:</strong> Fixed at <strong>256 KiB (262,144 bytes)</strong>. A 10 MB file has 40 chunks; a 50 MB file has 200 chunks.</li>
    <li><strong>SHA-256 Manifest:</strong> Before distribution begins, a JSON manifest is generated. It stores the exact SHA-256 hash of every single chunk plus the global <code>file_id</code>.</li>
    <li><strong>Tamper Proof:</strong> When a peer finishes downloading a chunk, it hashes the 262,144 bytes. If the hash matches the manifest, it writes it to disk and marks it verified. If corrupted (e.g. injected network fault), the chunk is rejected and automatically re-requested.</li>
  </ul>

  <!-- PAGE BREAK -->
  <div class="page-break"></div>

  <!-- SECTION 4: THE WIRE PROTOCOL -->
  <h2>4. The Custom Wire Protocol (Binary Framing)</h2>
  <p>
    Peers communicate over raw asynchronous TCP sockets on port <code>6881</code>. Every single message transmitted adheres to a strict binary length-prefixed specification:
  </p>

  <div class="diagram-box">
┌─────────────────────────┬────────────────────────┬────────────────────────────────────────────────────────┐
│  4 Bytes (Big-Endian)   │     1 Byte (Enum)      │                        Payload                         │
│  Message Length (1 + L) │   Message Type Code    │             (Variable Length L bytes)                  │
└─────────────────────────┴────────────────────────┴────────────────────────────────────────────────────────┘
  </div>

  <table>
    <thead>
      <tr>
        <th style="width: 12%;">Type Code</th>
        <th style="width: 18%;">Message Name</th>
        <th style="width: 35%;">Payload Format</th>
        <th style="width: 35%;">Purpose in Swarm</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <td><code>0x00 (0)</code></td>
        <td><strong>HANDSHAKE</strong></td>
        <td><code>P2PSWARM1</code> (9B) + <code>file_id</code> (32B) + <code>peer_id</code> (20B)</td>
        <td>Initial greeting. Validates protocol version and verifies both peers want the exact same file.</td>
      </tr>
      <tr>
        <td><code>0x01 (1)</code></td>
        <td><strong>BITFIELD</strong></td>
        <td>Packed bytes (<code>ceil(num_chunks / 8)</code> bytes)</td>
        <td>Sent immediately after handshake. Bit <code>1</code> = I have this chunk; bit <code>0</code> = I don't.</td>
      </tr>
      <tr>
        <td><code>0x02 (2)</code></td>
        <td><strong>REQUEST</strong></td>
        <td><code>4 Bytes: chunk_index</code> (Big-Endian integer)</td>
        <td>"Please send me chunk number <em>i</em>."</td>
      </tr>
      <tr>
        <td><code>0x03 (3)</code></td>
        <td><strong>PIECE</strong></td>
        <td><code>4 Bytes: chunk_index</code> + Raw 256 KiB data</td>
        <td>Carries the actual payload data of the requested piece.</td>
      </tr>
      <tr>
        <td><code>0x04 (4)</code></td>
        <td><strong>HAVE</strong></td>
        <td><code>4 Bytes: chunk_index</code> (Big-Endian integer)</td>
        <td>Broadcast message: "I just verified chunk <em>i</em>, you can now request it from me!"</td>
      </tr>
    </tbody>
  </table>

  <!-- SECTION 5: SMART ALGORITHMS -->
  <h2>5. Intelligent Swarm Algorithms</h2>
  <p>If every leecher downloaded chunks in sequential order (0, 1, 2, 3...), they would all be competing for the same pieces and wouldn't be able to help each other. The swarm implements several clever algorithms to maximize performance:</p>

  <div class="grid-2">
    <div class="card">
      <div class="card-head">
        <span>Rarest-First Selection</span>
        <span class="badge badge-amber">Anti-Extinction</span>
      </div>
      <p>Peers inspect their neighbors' bitfields and calculate how many copies of each chunk exist. They prioritize downloading the rarest chunk in the swarm. If the seed suddenly goes offline, rare pieces have already been replicated!</p>
    </div>
    <div class="card">
      <div class="card-head">
        <span>Random-First Bootstrap</span>
        <span class="badge badge-blue">Quick Start</span>
      </div>
      <p>A brand-new leecher with zero chunks needs pieces fast so it can start uploading to others. The first <strong>4 chunks</strong> are chosen completely at random to bootstrap peer trading as quickly as possible.</p>
    </div>
    <div class="card">
      <div class="card-head">
        <span>Pipelining (Depth = 5)</span>
        <span class="badge badge-purple">High Throughput</span>
      </div>
      <p>Rather than sending a request and waiting idle for the data before asking for the next piece (stop-and-wait), each peer keeps <strong>5 requests in-flight simultaneously</strong>, keeping the TCP pipe saturated.</p>
    </div>
    <div class="card">
      <div class="card-head">
        <span>Token Bucket Shaping</span>
        <span class="badge badge-green">Realistic Rates</span>
      </div>
      <p>To simulate real broadband links, strict rate limiters throttle upload speeds: <strong>20 Mbps for the Seed</strong> and <strong>5 Mbps for each Leecher</strong>, matching the project proposal specifications.</p>
    </div>
  </div>

  <!-- SECTION 6: DUAL NETWORK BACKENDS -->
  <h2>6. Dual Network Execution Backends</h2>
  <p>The system is engineered to run seamlessly in two completely different deployment modes:</p>

  <div class="callout">
    <div class="callout-title">Mode A: Emulation Backend (Cross-Platform · No Root Required)</div>
    <p>Runs on standard Linux, macOS, and Windows on localhost (<code>127.0.0.1</code>). Network latency is simulated via an asynchronous timestamp delay queue (cross-subnet traffic receives realistic delay), and packet loss is modeled using the mathematical <strong>Mathis TCP throughput formula</strong>.</p>
  </div>

  <div class="callout amber">
    <div class="callout-title">Mode B: Mininet Backend (Linux Root · Graded Network Topologies)</div>
    <p>Spawns real Linux network namespaces, Open vSwitch virtual switches, and 2 real Linux routers (<code>R1</code> and <code>R2</code>) across 3 distinct subnets. Traffic crossing the R1–R2 transit link is subjected to real Linux kernel link impairments using <code>tc netem</code> (real packet drops and physical delay). Packet captures are recorded as genuine <code>.pcapng</code> traces.</p>
  </div>

  <!-- PAGE BREAK -->
  <div class="page-break"></div>

  <!-- SECTION 7: DASHBOARD TOUR -->
  <h2>7. The Operations &amp; Telemetry Web Dashboard</h2>
  <p>
    The dashboard is an offline-capable, single-page application built with vanilla modern ES modules, D3.js v7, and Plotly.js. It features a dual-theme system (<strong>Oscilloscope Slate</strong> dark mode and <strong>Technical Blueprint</strong> light mode).
  </p>

  <table>
    <thead>
      <tr>
        <th style="width: 22%;">Page / Route</th>
        <th style="width: 38%;">Visual Identity &amp; Key Layout</th>
        <th style="width: 40%;">What It Shows &amp; Why It Matters</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <td><strong>Overview / Landing</strong><br><code>/</code></td>
        <td>Editorial asymmetric hero, interactive 3-subnet architecture graphic, and live status pill.</td>
        <td>Contains an interactive <strong>Kurose-Ross Bound Explorer</strong> where you can drag swarm size <em>N</em> and file size to see mathematical proof of P2P speedup.</td>
      </tr>
      <tr>
        <td><strong>Live Swarm</strong><br><code>/live</code></td>
        <td>Full-bleed D3.js canvas theater with animated bandwidth particles, zoom/pan, and right telemetry drawer.</td>
        <td>Visualizes active peer connections in real-time. Clicking any node slides open its progress bar, upload/download stats, and an inline <strong>"Kill Peer"</strong> chaos button.</td>
      </tr>
      <tr>
        <td><strong>Chunk Map</strong><br><code>/chunks</code></td>
        <td>HiDPI canvas bitfield matrix with hover crosshair HUD and bottom availability spectrum.</td>
        <td>Shows exact piece distribution. Toggle between <em>"Piece Ownership"</em> (who has what) and <em>"Source Attribution"</em> (which peer served which chunk).</td>
      </tr>
      <tr>
        <td><strong>Metrics</strong><br><code>/metrics</code></td>
        <td>Hairline KPI ledger (Seed Share, Agg Throughput, Fails) + stacked upload chart + completion race.</td>
        <td>Proves P2P efficiency: watch the <strong>Seed Share drop toward 30-40%</strong> as peer-to-peer uploads take over the workload!</td>
      </tr>
      <tr>
        <td><strong>Protocol Inspector</strong><br><code>/inspector</code></td>
        <td>Wireshark-style 3-pane packet analyzer with live counters, type chips, and byte-frame ruler.</td>
        <td>Streams raw binary frames live. Click any frame to inspect the <code>[4B Length][1B Type][Payload]</code> hex breakdown and copy Wireshark display filters.</td>
      </tr>
      <tr>
        <td><strong>Topology</strong><br><code>/topology</code></td>
        <td>Interactive 3-subnet routed blueprint + live terminal console and host IP directory.</td>
        <td>Displays Subnets A, B, and C, router routing tables (<code>ip route</code>), and an interactive <strong>Traceroute Runner</strong> between peers.</td>
      </tr>
      <tr>
        <td><strong>Run Control</strong><br><code>/control</code></td>
        <td>Preset launch cards, segmented parameter configurator, matrix runner, and live Chaos/Fault rack.</td>
        <td>One-click buttons to launch runs. Includes the <strong>POC Resilience Demo</strong> button and live link shaper (change RTT/Loss or kill a random peer mid-flight).</td>
      </tr>
      <tr>
        <td><strong>Results</strong><br><code>/results</code></td>
        <td>Dual Plotly graphs (Measured vs Theory curves), runs CSV table, and Historical Run Replay.</td>
        <td>Compares real measured run times against theoretical Kurose-Ross bounds. Clicking any recorded run opens a drawer to replay its telemetry.</td>
      </tr>
      <tr>
        <td><strong>Evidence</strong><br><code>/evidence</code></td>
        <td>Submission readiness checklist, packet capture vault, and screenshot lightbox gallery.</td>
        <td>Download the <code>tools/p2pswarm.lua</code> Wireshark dissector, download <code>.pcapng</code> traces, and inspect annotated screenshots for coursework grading.</td>
      </tr>
    </tbody>
  </table>

  <!-- SECTION 8: HOW TO RUN & DEMO -->
  <h2>8. Quick Start: How to Run &amp; Demo</h2>
  <p>To run the system locally on your machine, follow these simple steps:</p>

  <div class="card" style="margin-bottom: 10px;">
    <div class="card-head">Step 1: Start the Dashboard</div>
    <p>Run the dashboard command in your terminal (no root required for emulation mode):</p>
    <pre>.venv/bin/python -m swarm dashboard --backend emulation --port 8080</pre>
  </div>

  <div class="card" style="margin-bottom: 10px;">
    <div class="card-head">Step 2: Open the Browser</div>
    <p>Navigate to <code>http://127.0.0.1:8080</code>. You will land on the interactive <strong>Landing Page</strong>.</p>
  </div>

  <div class="card" style="margin-bottom: 10px;">
    <div class="card-head">Step 3: Trigger a Demo</div>
    <p>
      Click the prominent <strong>"⚡ Quick Demo"</strong> button in the top navigation bar or go to <strong>Run Control (<code>/control</code>)</strong> and click <strong>"Run POC Demo"</strong>.
    </p>
    <p>
      Switch to <strong>Live Swarm (<code>/live</code>)</strong> to watch the 8 leechers download from the seed, start exchanging pieces among themselves, and complete in ~15 seconds!
    </p>
  </div>

  <div class="callout green">
    <div class="callout-title">🎓 Demonstrating Resilience (Fault Tolerance)</div>
    While a download is running, navigate to <strong>Run Control (<code>/control</code>)</strong> and click <strong>"Kill Random Peer"</strong>. Watch the remaining peers seamlessly re-route requests, detect the missing peer, and complete the file download with 0 corrupted hashes!
  </div>

</body>
</html>
"""

def main():
    HTML_PATH.write_text(HTML_CONTENT, encoding="utf-8")
    print(f"Wrote guide HTML to: {HTML_PATH}")

    # Compile with Chromium headless
    cmd = [
        "chromium",
        "--headless",
        "--disable-gpu",
        "--run-all-compositor-stages-before-draw",
        f"--print-to-pdf={PDF_PATH}",
        "--no-pdf-header-footer",
        str(HTML_PATH),
    ]
    print(f"Compiling PDF via Chromium: {' '.join(cmd)}")
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        print(f"Error compiling PDF: {res.stderr}")
        return 1

    # Also copy to docs/ for convenience
    DOCS_PDF_PATH.write_bytes(PDF_PATH.read_bytes())

    size_kb = PDF_PATH.stat().st_size / 1024
    print(f"Successfully generated PDF: {PDF_PATH} ({size_kb:.1f} KB)")
    print(f"Copied to: {DOCS_PDF_PATH}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
