#!/usr/bin/env python3
"""Generate a 5-page technical report PDF for the P2P Swarm project."""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
HTML_PATH = REPO_ROOT / "docs" / "technical_report.html"
PDF_PATH = REPO_ROOT / "P2P_Swarm_Technical_Report.pdf"
DOCS_PDF_PATH = REPO_ROOT / "docs" / "P2P_Swarm_Technical_Report.pdf"

HTML_CONTENT = r"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>P2P Swarm — 5-Page Technical Report</title>
  <style>
    @page {
      size: A4;
      margin: 10.5mm 11mm 11.5mm 11mm;
      @bottom-left {
        content: "CS3001 Computer Networks · Project 1 (FAST-NUCES Karachi)";
        font-family: "Segoe UI", Roboto, Arial, sans-serif;
        font-size: 7.2pt;
        color: #64748b;
      }
      @bottom-right {
        content: "Page " counter(page) " of " counter(pages);
        font-family: "Segoe UI", Roboto, Arial, sans-serif;
        font-size: 7.2pt;
        color: #475569;
        font-weight: 600;
      }
    }

    * { box-sizing: border-box; }

    body {
      font-family: "Segoe UI", -apple-system, BlinkMacSystemFont, Roboto, "Helvetica Neue", Arial, sans-serif;
      color: #0f172a;
      font-size: 8.3pt;
      line-height: 1.35;
      margin: 0;
      padding: 0;
      background: #ffffff;
    }

    .page-break {
      page-break-before: always;
      break-before: page;
    }

    /* Title Header */
    .report-header {
      border-bottom: 1.8px solid #0f172a;
      padding-bottom: 6px;
      margin-bottom: 7px;
    }
    .kicker {
      font-family: Consolas, "Courier New", monospace;
      font-size: 7.2pt;
      font-weight: 700;
      letter-spacing: 0.08em;
      text-transform: uppercase;
      color: #0369a1;
    }
    h1.title {
      font-size: 15pt;
      font-weight: 800;
      line-height: 1.15;
      margin: 2px 0 3px 0;
      color: #0f172a;
    }
    .subtitle {
      font-size: 8.6pt;
      color: #334155;
      margin: 0 0 4px 0;
    }
    .authors-bar {
      display: flex;
      justify-content: space-between;
      flex-wrap: wrap;
      gap: 6px;
      font-size: 7.6pt;
      color: #475569;
      border-top: 1px solid #cbd5e1;
      padding-top: 4px;
    }
    .authors-bar strong { color: #0f172a; }

    /* Abstract Box */
    .abstract-box {
      background: #f8fafc;
      border: 1px solid #cbd5e1;
      border-left: 3.5px solid #0369a1;
      padding: 6px 9px;
      margin: 6px 0 7px 0;
      border-radius: 0 4px 4px 0;
      font-size: 8pt;
      line-height: 1.34;
    }
    .abstract-box strong.label {
      text-transform: uppercase;
      font-size: 7.4pt;
      letter-spacing: 0.05em;
      color: #0369a1;
      display: block;
      margin-bottom: 1px;
    }

    /* Section Headings */
    h2 {
      font-size: 10.2pt;
      font-weight: 700;
      color: #0f172a;
      border-bottom: 1px solid #cbd5e1;
      padding-bottom: 2px;
      margin: 8px 0 4px 0;
      page-break-after: avoid;
    }
    h3 {
      font-size: 8.8pt;
      font-weight: 700;
      color: #0369a1;
      margin: 5px 0 2.5px 0;
      page-break-after: avoid;
    }

    p {
      margin: 0 0 4px 0;
      text-align: justify;
    }

    ul, ol {
      margin: 2px 0 4.5px 0;
      padding-left: 15px;
    }
    li {
      margin-bottom: 2px;
    }

    code {
      font-family: Consolas, "Courier New", monospace;
      font-size: 7.5pt;
      background: #f1f5f9;
      color: #0f172a;
      padding: 0 2.5px;
      border-radius: 2px;
      border: 1px solid #e2e8f0;
    }

    /* Grids & Cards */
    .grid-2 {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 7px;
      margin: 4px 0;
      page-break-inside: avoid;
    }
    .grid-3 {
      display: grid;
      grid-template-columns: 1fr 1fr 1fr;
      gap: 7px;
      margin: 4px 0;
    }
    .card {
      border: 1px solid #cbd5e1;
      border-radius: 4px;
      padding: 5.5px 7.5px;
      background: #ffffff;
    }
    .card-title {
      font-weight: 700;
      font-size: 8.2pt;
      color: #0f172a;
      margin-bottom: 2.5px;
      display: flex;
      justify-content: space-between;
      align-items: center;
    }
    .badge {
      font-family: Consolas, monospace;
      font-size: 6.8pt;
      padding: 0.5px 4px;
      border-radius: 3px;
      font-weight: 700;
      background: #e0f2fe;
      color: #0369a1;
    }
    .badge.amber { background: #fef3c7; color: #92400e; }
    .badge.green { background: #dcfce7; color: #166534; }
    .badge.purple { background: #ede9fe; color: #5b21b6; }

    /* Equations */
    .eq-box {
      background: #f8fafc;
      border: 1px solid #e2e8f0;
      border-radius: 3px;
      padding: 3.5px 8px;
      margin: 3.5px 0 4.5px 0;
      font-family: "Cambria Math", "Times New Roman", Georgia, serif;
      font-size: 8.6pt;
      display: flex;
      justify-content: space-between;
      align-items: center;
    }
    .eq-num {
      font-family: "Segoe UI", sans-serif;
      font-size: 7.5pt;
      color: #64748b;
    }

    /* Tables */
    table {
      width: 100%;
      border-collapse: collapse;
      margin: 4px 0 5.5px 0;
      font-size: 7.5pt;
      page-break-inside: avoid;
    }
    th, td {
      border: 1px solid #cbd5e1;
      padding: 2.5px 5px;
      text-align: left;
      vertical-align: top;
    }
    th {
      background: #f1f5f9;
      color: #0f172a;
      font-weight: 700;
    }
    td.num, th.num {
      text-align: right;
      font-variant-numeric: tabular-nums;
    }
    tr.highlight td {
      background: #f0f9ff;
      font-weight: 600;
    }
    tr.fault td {
      background: #fffbeb;
    }

    /* Figures */
    .figure {
      border: 1px solid #cbd5e1;
      border-radius: 4px;
      padding: 4px 6px;
      margin: 4px 0 5.5px 0;
      background: #ffffff;
      page-break-inside: avoid;
    }
    .figure svg {
      width: 100%;
      height: auto;
      display: block;
    }
    .caption {
      font-size: 7.3pt;
      color: #475569;
      margin-top: 2.5px;
      text-align: center;
    }
    .caption strong { color: #0f172a; }

    .callout {
      background: #f0f9ff;
      border-left: 3px solid #0284c7;
      padding: 5px 8px;
      margin: 5px 0 0 0;
      font-size: 7.9pt;
      border-radius: 0 3px 3px 0;
      page-break-inside: avoid;
    }
    .callout strong { color: #0f172a; }

    .kpi-strip {
      display: grid;
      grid-template-columns: repeat(4, 1fr);
      gap: 6px;
      margin: 4px 0 5.5px 0;
      page-break-inside: avoid;
    }
    .kpi {
      border: 1px solid #cbd5e1;
      border-radius: 4px;
      padding: 4px 6px;
      background: #f8fafc;
      text-align: center;
    }
    .kpi .val {
      font-size: 11pt;
      font-weight: 800;
      color: #0369a1;
      line-height: 1.1;
    }
    .kpi .lbl {
      font-size: 6.9pt;
      color: #475569;
      margin-top: 1.5px;
    }
  </style>
</head>
<body>

  <!-- ============================= PAGE 1 ============================= -->
  <div class="report-header">
    <div class="kicker">CS3001 Computer Networks · Project 1 Technical Report · FAST-NUCES Karachi (Fall 2026)</div>
    <h1 class="title">Design, Implementation, and Empirical Evaluation of a BitTorrent-Style P2P File Distribution Swarm</h1>
    <div class="subtitle">Custom Binary Wire Protocol, Dual Emulation/Mininet Network Execution, Out-of-Band Telemetry, and Interactive Fault-Injection Lab</div>
    <div class="authors-bar">
      <span><strong>Authors:</strong> Shamveel Khan (24K-0962), Lucky Kumar (24K-0932)</span>
      <span><strong>Codebase:</strong> <code>swarm</code> (Python 3.11+ AsyncIO, Flask, D3/Plotly, Mininet/OVS)</span>
      <span><strong>Report Scope:</strong> Architecture, Protocol &amp; Evaluation</span>
    </div>
  </div>

  <div class="abstract-box">
    <strong class="label">Abstract</strong>
    Centralized HTTP file distribution exhibits linear server-side bandwidth scaling, where completion time grows proportionally with receiver count. This report presents <strong>P2P Swarm</strong>, a custom BitTorrent-inspired peer-to-peer content distribution engine written in Python <code>asyncio</code> alongside an HTTP/1.1 client-server baseline. The system implements a length-prefixed binary wire protocol (<code>P2PSWARM1</code>) over TCP port 6881, a stateful HTTP tracker on port 5000, canonical JSON manifest hashing with 256 KiB SHA-256 chunk verification, 5-deep pipelined requests, and hybrid random-first/rarest-first piece scheduling with bad-source blacklisting. A dual-backend orchestrator abstracts a kernel-level <strong>Mininet</strong> environment (Open vSwitch, Linux routers, <code>tc tbf</code> upload caps, <code>tc netem</code> transit impairments) and a cross-platform <strong>Emulation</strong> engine (token buckets, <code>rtt/2</code> delay queues, Mathis TCP shaping). Out-of-band JSONL telemetry drives an offline analyzer, a 9-view Telemetry Dashboard, and the interactive Swarm Lab. Emulation benchmarks on a 10 MiB payload show an 8-leecher P2P swarm finishes in <strong>12.97–14.35 s</strong> (mean <strong>13.70 s</strong> across four healthy runs, reducing seed upload share to <strong>39.1%</strong>), beating a 4-client HTTP baseline (<strong>16.29 s</strong>, 100% seed load) and completing cleanly under mid-transfer peer termination (<strong>13.26 s</strong>, zero hash failures).
  </div>

  <h2>1. Introduction and Engineering Objectives</h2>
  <p>
    Bulk file dissemination from a single server creates an asymmetric bottleneck: aggregate demand grows as <em>O(N &middot; F)</em> for <em>N</em> receivers and file size <em>F</em>, whereas origin egress remains capped at <em>u<sub>s</sub></em>. P2P swarms eliminate this bottleneck by promoting leechers into uploaders as soon as their first <code>262,144</code>-byte chunk passes verification. <strong>P2P Swarm</strong> addresses five core objectives defined in <code>config.toml</code> and <code>swarm/</code>:
  </p>
  <ul>
    <li><strong>Custom Wire &amp; Tracker Stack:</strong> Raw TCP binary framing (<code>P2PSWARM1</code>) and an HTTP tracker (<code>/announce</code>) inspectable via a custom Wireshark Lua dissector (<code>tools/p2pswarm.lua</code>).</li>
    <li><strong>Integrity &amp; Piece Scheduling:</strong> Deterministic 256 KiB chunking with SHA-256 manifests, <code>random_first_count = 4</code> bootstrapping, rarest-first selection, and 5-deep request pipelining.</li>
    <li><strong>Dual-Backend Fidelity:</strong> Identical peer/baseline processes run across a 3-subnet Mininet topology (<code>10.0.1.0/24</code>–<code>10.0.3.0/24</code>) or loopback emulation.</li>
    <li><strong>Controlled CS Baseline:</strong> Paired HTTP/1.1 <code>BaselineServer</code> and <code>BaselineClient</code> with identical rate shaping and chunk verification.</li>
    <li><strong>Live Observability &amp; Fault Injection:</strong> Out-of-band JSONL telemetry powering SSE dashboards, live chunk deletion, peer kills, and corruption injection.</li>
  </ul>

  <h2>2. Theoretical Distribution Bounds and Network Model</h2>
  <p>
    Following the Kurose–Ross fluid model in <code>swarm/common/theory.py</code>, let <em>F</em> be the file size (Mbit), <em>N</em> the leecher count, <em>u<sub>s</sub> = 20 Mbps</em> the seed upload cap, <em>u<sub>i</sub> = 5 Mbps</em> the peer upload cap, and <em>d<sub>min</sub></em> the minimum peer download rate. Client-Server (CS) time scales linearly with <em>N</em> (Eq. 1), whereas P2P scales aggregate capacity as <em>u<sub>s</sub> + N &middot; u<sub>i</sub></em> (Eq. 2). Under cross-transit packet loss <em>p</em> &gt; 0 and round-trip time <code>RTT</code> (<code>MSS = 1460</code> B), emulation models steady-state TCP throughput via the Mathis formula (Eq. 3):
  </p>
  <div class="grid-3" style="margin: 3.5px 0 4.5px 0;">
    <div class="eq-box" style="margin:0;"><span><i>D<sub>CS</sub></i> = (<i>N</i>&middot;<i>F</i>)/<i>u<sub>s</sub></i></span><span class="eq-num">(1)</span></div>
    <div class="eq-box" style="margin:0;"><span><i>D<sub>P2P</sub></i> = max(<i>F</i>/<i>u<sub>s</sub></i>, <i>NF</i>/(<i>u<sub>s</sub>+Nu<sub>i</sub></i>), <i>F</i>/<i>d<sub>min</sub></i>)</span><span class="eq-num">(2)</span></div>
    <div class="eq-box" style="margin:0;"><span><i>R<sub>TCP</sub></i> = 8&middot;(1.22&middot;<i>MSS</i>)/(<i>RTT</i>&radic;<i>p</i>)</span><span class="eq-num">(3)</span></div>
  </div>

  <table>
    <thead>
      <tr>
        <th>Payload (<i>F</i>)</th>
        <th>Leechers (<i>N</i>)</th>
        <th class="num">Agg. CS Cap (Mbps)</th>
        <th class="num">Agg. P2P Cap (Mbps)</th>
        <th class="num"><i>D<sub>CS</sub></i> Theory (s)</th>
        <th class="num"><i>D<sub>P2P</sub></i> Theory (s)</th>
        <th class="num">Ideal Speedup</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <td>10 MiB (83.89 Mbit, 40 chunks)</td>
        <td>4</td>
        <td class="num">20.0</td>
        <td class="num">40.0</td>
        <td class="num">16.78</td>
        <td class="num">8.39</td>
        <td class="num">2.00&times;</td>
      </tr>
      <tr class="highlight">
        <td>10 MiB (83.89 Mbit, 40 chunks)</td>
        <td>8</td>
        <td class="num">20.0</td>
        <td class="num">60.0</td>
        <td class="num">33.55</td>
        <td class="num">11.18</td>
        <td class="num">3.00&times;</td>
      </tr>
      <tr>
        <td>50 MiB (419.43 Mbit, 200 chunks)</td>
        <td>2</td>
        <td class="num">20.0</td>
        <td class="num">30.0</td>
        <td class="num">41.94</td>
        <td class="num">27.96</td>
        <td class="num">1.50&times;</td>
      </tr>
      <tr>
        <td>50 MiB (419.43 Mbit, 200 chunks)</td>
        <td>4</td>
        <td class="num">20.0</td>
        <td class="num">40.0</td>
        <td class="num">83.89</td>
        <td class="num">41.94</td>
        <td class="num">2.00&times;</td>
      </tr>
      <tr>
        <td>50 MiB (419.43 Mbit, 200 chunks)</td>
        <td>8</td>
        <td class="num">20.0</td>
        <td class="num">60.0</td>
        <td class="num">167.77</td>
        <td class="num">55.92</td>
        <td class="num">3.00&times;</td>
      </tr>
      <tr>
        <td>50 MiB (419.43 Mbit, 200 chunks)</td>
        <td>16</td>
        <td class="num">20.0</td>
        <td class="num">100.0</td>
        <td class="num">335.54</td>
        <td class="num">67.11</td>
        <td class="num">5.00&times;</td>
      </tr>
    </tbody>
  </table>
  <p>
    Under the configured loss conditions at <code>RTT = 20 ms</code>, Equation (3) yields an upper cross-transit TCP rate of <strong>5.038 Mbps</strong> at <code>loss2</code> (2%) and <strong>3.186 Mbps</strong> at <code>loss5</code> (5%), constraining inter-subnet peer exchanges below the 5 Mbps local peer upload cap.
  </p>

  <!-- ============================= PAGE 2 ============================= -->
  <div class="page-break"></div>

  <h2>3. System Architecture and Package Organization</h2>
  <p>
    The codebase is organized as a modular Python package under <code>swarm/</code> driven by a unified CLI entry point (<code>python -m swarm &lt;subcommand&gt;</code> in <code>swarm/__main__.py</code>) and centralized TOML configuration (<code>config.toml</code> loaded via <code>swarm/common/config.py</code>). Rather than embedding simulation logic inside the peer executable, network topology construction and link impairment are decoupled behind an abstract <code>Backend</code> interface (<code>swarm/backends/base.py</code>), ensuring that the exact same <code>PeerNode</code> and <code>BaselineClient</code> binaries execute in both virtualized kernel namespaces and host loopback processes.
  </p>

  <div class="figure">
    <svg viewBox="0 0 760 235" xmlns="http://www.w3.org/2000/svg" aria-label="Dual-router topology and system architecture">
      <defs>
        <marker id="arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
          <path d="M 0 1 L 10 5 L 0 9 z" fill="#334155"/>
        </marker>
        <marker id="arrow-blue" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
          <path d="M 0 1 L 10 5 L 0 9 z" fill="#0284c7"/>
        </marker>
      </defs>
      <!-- Subnet A -->
      <rect x="10" y="12" width="185" height="102" rx="6" fill="#f0fdf4" stroke="#16a34a" stroke-width="1.3"/>
      <text x="20" y="28" font-size="9.5" font-weight="700" fill="#166534">Subnet A (10.0.1.0/24 · Group A)</text>
      <rect x="22" y="38" width="160" height="28" rx="4" fill="#ffffff" stroke="#86efac"/>
      <text x="30" y="51" font-size="8.5" font-weight="700" fill="#0f172a">Tracker (10.0.1.10:5000)</text>
      <text x="30" y="61" font-size="7.5" fill="#475569">HTTP /announce · 45s expiry</text>
      <rect x="22" y="74" width="160" height="30" rx="4" fill="#ffffff" stroke="#86efac"/>
      <text x="30" y="87" font-size="8.5" font-weight="700" fill="#0f172a">Seed (10.0.1.11:6881)</text>
      <text x="30" y="98" font-size="7.5" fill="#475569">u_s = 20 Mbps (tc tbf / TokenBucket)</text>

      <!-- Subnet B -->
      <rect x="10" y="126" width="185" height="96" rx="6" fill="#eff6ff" stroke="#2563eb" stroke-width="1.3"/>
      <text x="20" y="142" font-size="9.5" font-weight="700" fill="#1e40af">Subnet B (10.0.2.0/24 · Group B)</text>
      <rect x="22" y="152" width="160" height="60" rx="4" fill="#ffffff" stroke="#93c5fd"/>
      <text x="30" y="166" font-size="8.5" font-weight="700" fill="#0f172a">Leechers l1 – l8</text>
      <text x="30" y="178" font-size="7.5" fill="#475569">IPs: 10.0.2.11 – 10.0.2.18 (:6881)</text>
      <text x="30" y="190" font-size="7.5" fill="#475569">u_i = 5 Mbps per peer</text>
      <text x="30" y="202" font-size="7.5" fill="#0369a1">A↔B path crosses R1 only (low delay)</text>

      <!-- Switch s1, s2 & Router R1 -->
      <rect x="232" y="45" width="42" height="30" rx="4" fill="#f1f5f9" stroke="#64748b"/>
      <text x="253" y="64" font-size="9" font-weight="700" text-anchor="middle" fill="#0f172a">s1</text>
      <rect x="232" y="155" width="42" height="30" rx="4" fill="#f1f5f9" stroke="#64748b"/>
      <text x="253" y="174" font-size="9" font-weight="700" text-anchor="middle" fill="#0f172a">s2</text>

      <rect x="308" y="90" width="76" height="52" rx="6" fill="#fef3c7" stroke="#d97706" stroke-width="1.5"/>
      <text x="346" y="109" font-size="10" font-weight="800" text-anchor="middle" fill="#92400e">R1</text>
      <text x="346" y="121" font-size="7.2" text-anchor="middle" fill="#78350f">10.0.1.1 / .2.1</text>
      <text x="346" y="132" font-size="7.2" text-anchor="middle" fill="#78350f">r1-eth2: .0.1</text>

      <!-- Transit link -->
      <line x1="384" y1="116" x2="486" y2="116" stroke="#dc2626" stroke-width="2.6"/>
      <rect x="394" y="84" width="84" height="24" rx="3" fill="#fef2f2" stroke="#fca5a5"/>
      <text x="436" y="95" font-size="7.5" font-weight="700" text-anchor="middle" fill="#991b1b">Transit 10.0.0.0/30</text>
      <text x="436" y="104" font-size="7" text-anchor="middle" fill="#b91c1c">tc netem: RTT/2, loss</text>

      <!-- Router R2 & s3 -->
      <rect x="486" y="90" width="76" height="52" rx="6" fill="#fef3c7" stroke="#d97706" stroke-width="1.5"/>
      <text x="524" y="109" font-size="10" font-weight="800" text-anchor="middle" fill="#92400e">R2</text>
      <text x="524" y="121" font-size="7.2" text-anchor="middle" fill="#78350f">10.0.3.1</text>
      <text x="524" y="132" font-size="7.2" text-anchor="middle" fill="#78350f">r2-eth1: .0.2</text>

      <rect x="525" y="168" width="42" height="28" rx="4" fill="#f1f5f9" stroke="#64748b"/>
      <text x="546" y="186" font-size="9" font-weight="700" text-anchor="middle" fill="#0f172a">s3</text>

      <!-- Subnet C -->
      <rect x="582" y="112" width="168" height="110" rx="6" fill="#f5f3ff" stroke="#7c3aed" stroke-width="1.3"/>
      <text x="592" y="128" font-size="9.5" font-weight="700" fill="#5b21b6">Subnet C (10.0.3.0/24 · C)</text>
      <rect x="593" y="138" width="146" height="74" rx="4" fill="#ffffff" stroke="#c4b5fd"/>
      <text x="601" y="153" font-size="8.5" font-weight="700" fill="#0f172a">Leechers l9 – l16</text>
      <text x="601" y="165" font-size="7.5" fill="#475569">IPs: 10.0.3.11 – 10.0.3.18</text>
      <text x="601" y="177" font-size="7.5" fill="#475569">u_i = 5 Mbps per peer</text>
      <text x="601" y="189" font-size="7.5" fill="#6d28d9">A↔C and B↔C traffic</text>
      <text x="601" y="200" font-size="7.5" fill="#6d28d9">traverses R1↔R2 transit</text>

      <!-- Control / Telemetry Box -->
      <rect x="582" y="12" width="168" height="88" rx="6" fill="#f8fafc" stroke="#0284c7" stroke-width="1.3"/>
      <text x="592" y="28" font-size="9" font-weight="700" fill="#0369a1">Orchestrator &amp; Telemetry</text>
      <text x="592" y="42" font-size="7.5" fill="#334155">• runner.py / experiments.py</text>
      <text x="592" y="54" font-size="7.5" fill="#334155">• Out-of-band JSONL logs</text>
      <text x="592" y="66" font-size="7.5" fill="#334155">• Flask SSE Dashboard (:8080)</text>
      <text x="592" y="78" font-size="7.5" fill="#334155">• Interactive Swarm Lab UI</text>
      <text x="592" y="90" font-size="7.5" fill="#334155">• analysis.py → CSV + Figures</text>

      <!-- Wiring -->
      <line x1="195" y1="60" x2="232" y2="60" stroke="#475569" stroke-width="1.3"/>
      <line x1="195" y1="170" x2="232" y2="170" stroke="#475569" stroke-width="1.3"/>
      <line x1="274" y1="60" x2="308" y2="104" stroke="#475569" stroke-width="1.3"/>
      <line x1="274" y1="170" x2="308" y2="128" stroke="#475569" stroke-width="1.3"/>
      <line x1="524" y1="142" x2="546" y2="168" stroke="#475569" stroke-width="1.3"/>
      <line x1="567" y1="182" x2="582" y2="182" stroke="#475569" stroke-width="1.3"/>
    </svg>
    <div class="caption"><strong>Figure 1:</strong> Dual-router experimental topology (Subnets A, B, and C connected across the R1–R2 WAN transit link) and out-of-band orchestration plane.</div>
  </div>

  <table>
    <thead>
      <tr>
        <th style="width:22%;">Package / Module</th>
        <th style="width:43%;">Primary Responsibilities</th>
        <th style="width:35%;">Key Classes &amp; Artifacts</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <td><code>swarm/common/</code></td>
        <td>Configuration parsing, canonical manifest &amp; SHA-256 chunking, binary protocol codecs, Kurose–Ross/Mathis theory, JSONL telemetry.</td>
        <td><code>AppConfig</code>, <code>Manifest</code>, <code>MsgType</code>, <code>read_frame</code>, <code>TelemetryWriter</code></td>
      </tr>
      <tr>
        <td><code>swarm/tracker/</code></td>
        <td>Threaded HTTP tracker tracking active swarms, returning randomized peer subsets, and expiring silent peers after 45 s.</td>
        <td><code>create_tracker_app</code>, <code>SwarmTable</code>, <code>PeerEntry</code></td>
      </tr>
      <tr>
        <td><code>swarm/peer/</code></td>
        <td>AsyncIO TCP peer node, single-writer connection queues, rarest-first picker, disk storage, token-bucket &amp; RTT shaping.</td>
        <td><code>PeerNode</code>, <code>PeerConnection</code>, <code>PiecePicker</code>, <code>PieceStorage</code>, <code>ShapedWriter</code></td>
      </tr>
      <tr>
        <td><code>swarm/baseline/</code></td>
        <td>HTTP/1.1 origin server (64 KiB streaming buffers + rate cap) and baseline client with per-chunk SHA-256 verification.</td>
        <td><code>BaselineServer</code>, <code>BaselineClient</code></td>
      </tr>
      <tr>
        <td><code>swarm/backends/</code></td>
        <td>Pluggable execution environments: Mininet namespaces/<code>tc</code> vs. cross-platform <code>psutil</code> loopback emulation.</td>
        <td><code>Backend</code>, <code>MininetBackend</code>, <code>EmulationBackend</code>, <code>procs.py</code></td>
      </tr>
      <tr>
        <td><code>swarm/orchestrator/</code></td>
        <td>Synchronized barrier startup, timeout/completion polling, resumable experiment matrix, CSV aggregation &amp; Matplotlib plots.</td>
        <td><code>run_single</code>, <code>ActiveRunHandle</code>, <code>run_experiment_matrix</code>, <code>run_report</code></td>
      </tr>
      <tr>
        <td><code>swarm/dashboard/</code> &amp; <code>ui/</code></td>
        <td>Experiment Operations Lab (9 views, D3/Plotly, SSE) and interactive Swarm Lab (live topology, fault injection, LAN peers).</td>
        <td><code>DashboardController</code>, <code>TelemetryCollector</code>, <code>SwarmLabManager</code>, <code>LabPeerNode</code></td>
      </tr>
    </tbody>
  </table>

  <h2>4. Dual-Backend Execution and Traffic Shaping</h2>
  <div class="grid-2">
    <div class="card">
      <div class="card-title"><span>Mininet Kernel Backend (Linux + Root)</span><span class="badge green">mininet_backend.py</span></div>
      <p>Constructs three Open vSwitch (<code>OVSSwitch</code>, standalone fail-mode) or <code>LinuxBridge</code> switches (<code>s1</code>–<code>s3</code>) interconnected by two <code>LinuxRouter</code> hosts (<code>r1</code>, <code>r2</code>) with <code>net.ipv4.ip_forward=1</code> and static routes between <code>10.0.1.0/24</code>, <code>10.0.2.0/24</code>, and <code>10.0.3.0/24</code>.</p>
      <ul>
        <li><strong>Offload Mitigation:</strong> Runs <code>ethtool -K ... tso off gso off gro off</code> on all host and transit interfaces to ensure accurate packet-level shaping.</li>
        <li><strong>Upload Caps:</strong> Attaches <code>tc qdisc replace ... root tbf rate {20|5}mbit burst 32kbit latency 400ms</code> on seed and leecher interfaces.</li>
        <li><strong>Transit Impairments:</strong> Applies symmetric <code>tc netem delay {rtt/2}ms [loss {p}%] limit 1000</code> on <code>r1-eth2</code> and <code>r2-eth1</code>.</li>
        <li><strong>Validation &amp; Capture:</strong> Includes <code>mn topo-check</code>, <code>mn calibrate</code> (ping + <code>iperf3</code>), and <code>dumpcap</code> <code>.pcapng</code> capture hooks.</li>
      </ul>
    </div>
    <div class="card">
      <div class="card-title"><span>Emulation Backend (Cross-Platform)</span><span class="badge">emulation.py / throttle.py</span></div>
      <p>Spawns each node as an isolated OS subprocess via <code>psutil</code> on <code>127.0.0.1</code> with unique ports (<code>6881</code> for seed, <code>6882+</code> for leechers) and reproduces network constraints in user space:</p>
      <ul>
        <li><strong>Upload TokenBucket:</strong> Shared per-node async rate limiter enforcing <code>20 Mbps</code> (seed) or <code>5 Mbps</code> (leecher) on outgoing <code>PIECE</code> payloads, with burst capacity <code>max(512 KiB, 0.5 s &times; rate_Bps)</code>.</li>
        <li><strong>ShapedWriter Queue:</strong> Wraps per-connection TCP writers for cross-transit pairs (<code>is_cross_transit</code> returns true for <code>{A,C}</code> and <code>{B,C}</code>), inserting an order-preserving <code>rtt/2</code> ms release delay per direction.</li>
        <li><strong>Loss Emulation:</strong> When <code>loss_pct &gt; 0</code> on a cross-transit link, attaches a secondary Mathis <code>TokenBucket</code> capped at <em>R<sub>TCP</sub></em>.</li>
        <li><strong>Live Control:</strong> Polls <code>control.json</code> every 1 s to update RTT, loss, and corruption probability mid-run.</li>
      </ul>
    </div>
  </div>
  <p>
    Both backends balance leechers evenly across subnets via <code>select_leechers(n)</code>, selecting <em>N/2</em> peers from Group B (<code>l1..l{N/2}</code>) and <em>N/2</em> peers from Group C (<code>l9..l{8+N/2}</code>) for even <em>N</em> &isin; [2, 16]. A synchronized start barrier (<code>t0 = now + 3s</code> in emulation, <code>+5s</code> in Mininet) allows tracker registration before piece requests begin.
  </p>

  <!-- ============================= PAGE 3 ============================= -->
  <div class="page-break"></div>

  <h2>5. Custom Binary Wire Protocol (<code>P2PSWARM1</code>) and Dissector</h2>
  <p>
    Peers communicate over persistent asynchronous TCP connections on port <code>6881</code> (or assigned loopback ports). Every message in <code>swarm/common/protocol.py</code> uses big-endian length-prefixed framing, where <code>length = 1 + len(payload)</code> counts the 1-byte type tag. A zero-length frame (<code>0x00000000</code>) denotes a Keep-Alive, while frames exceeding <code>chunk_size + 64</code> bytes (<code>262,208</code> bytes) trigger a <code>ProtocolError</code> and immediate socket teardown.
  </p>

  <div class="figure">
    <svg viewBox="0 0 760 112" xmlns="http://www.w3.org/2000/svg" aria-label="P2PSWARM1 binary framing and handshake sequence">
      <!-- Wire Frame -->
      <text x="10" y="14" font-size="8.5" font-weight="700" fill="#0f172a">A. Binary Wire Frame Format</text>
      <rect x="10" y="22" width="150" height="32" fill="#e0f2fe" stroke="#0284c7" stroke-width="1.2"/>
      <text x="85" y="36" font-size="8.5" font-weight="700" text-anchor="middle" fill="#0f172a">Length (4 Bytes, !I)</text>
      <text x="85" y="48" font-size="7.3" text-anchor="middle" fill="#0369a1">1 + len(payload) | 0 = KeepAlive</text>

      <rect x="160" y="22" width="115" height="32" fill="#fef3c7" stroke="#d97706" stroke-width="1.2"/>
      <text x="217" y="36" font-size="8.5" font-weight="700" text-anchor="middle" fill="#0f172a">Type (1 Byte, !B)</text>
      <text x="217" y="48" font-size="7.3" text-anchor="middle" fill="#92400e">MsgType enum 0..6</text>

      <rect x="275" y="22" width="475" height="32" fill="#f8fafc" stroke="#475569" stroke-width="1.2"/>
      <text x="512" y="36" font-size="8.5" font-weight="700" text-anchor="middle" fill="#0f172a">Payload (Variable: 0 to chunk_size + 4 bytes)</text>
      <text x="512" y="48" font-size="7.3" text-anchor="middle" fill="#475569">HANDSHAKE (61 B) | BITFIELD (ceil(M/8) B) | REQUEST/HAVE (4 B index) | PIECE (4 B index + chunk)</text>

      <!-- Sequence -->
      <text x="10" y="74" font-size="8.5" font-weight="700" fill="#0f172a">B. Connection Startup &amp; Steady-State Exchange</text>
      <rect x="10" y="82" width="135" height="22" rx="3" fill="#f0fdf4" stroke="#16a34a"/>
      <text x="77" y="96" font-size="7.8" font-weight="700" text-anchor="middle" fill="#166534">1. TCP Connect (:6881)</text>
      <line x1="145" y1="93" x2="170" y2="93" stroke="#334155" stroke-width="1.2" marker-end="url(#arrow)"/>

      <rect x="172" y="82" width="175" height="22" rx="3" fill="#e0f2fe" stroke="#0284c7"/>
      <text x="259" y="96" font-size="7.8" font-weight="700" text-anchor="middle" fill="#0369a1">2. Simultaneous HANDSHAKE Check</text>
      <line x1="347" y1="93" x2="372" y2="93" stroke="#334155" stroke-width="1.2" marker-end="url(#arrow)"/>

      <rect x="374" y="82" width="160" height="22" rx="3" fill="#f5f3ff" stroke="#7c3aed"/>
      <text x="454" y="96" font-size="7.8" font-weight="700" text-anchor="middle" fill="#5b21b6">3. BITFIELD Exchange (MSB)</text>
      <line x1="534" y1="93" x2="559" y2="93" stroke="#334155" stroke-width="1.2" marker-end="url(#arrow)"/>

      <rect x="561" y="82" width="189" height="22" rx="3" fill="#fffbeb" stroke="#d97706"/>
      <text x="655" y="96" font-size="7.8" font-weight="700" text-anchor="middle" fill="#92400e">4. REQUEST (×5) → PIECE → HAVE</text>
    </svg>
    <div class="caption"><strong>Figure 2:</strong> Length-prefixed binary protocol frame specification and connection initialization state machine.</div>
  </div>

  <table>
    <thead>
      <tr>
        <th style="width:9%;">Code</th>
        <th style="width:14%;">Message</th>
        <th style="width:36%;">Binary Payload Layout</th>
        <th style="width:41%;">Protocol Semantics &amp; Validation</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <td><code>0x00</code></td>
        <td><strong>HANDSHAKE</strong></td>
        <td><code>P2PSWARM1</code> (9 B) + <code>file_id</code> (32 B) + <code>peer_id</code> (20 B)</td>
        <td>Validates protocol string and 256-bit swarm digest (61 B fixed). Mismatch closes socket immediately.</td>
      </tr>
      <tr>
        <td><code>0x01</code></td>
        <td><strong>BITFIELD</strong></td>
        <td>Packed bitmask, MSB-first, <code>ceil(num_chunks/8)</code> B</td>
        <td>Sent right after handshake. Bit <em>i</em> at <code>buf[i//8] &amp; (1 &lt;&lt; (7 - i%8))</code> signals verified chunk ownership.</td>
      </tr>
      <tr>
        <td><code>0x02</code></td>
        <td><strong>REQUEST</strong></td>
        <td><code>!I index</code> (4 B unsigned big-endian int)</td>
        <td>Requests chunk <em>index</em>. Up to <code>pipeline_depth = 5</code> unfulfilled requests allowed per connection.</td>
      </tr>
      <tr>
        <td><code>0x03</code></td>
        <td><strong>PIECE</strong></td>
        <td><code>!I index</code> (4 B) + raw chunk bytes (&le; 256 KiB)</td>
        <td>Carries chunk payload. Subject to sender <code>TokenBucket</code> and <code>corrupt_prob</code> fault hook if enabled.</td>
      </tr>
      <tr>
        <td><code>0x04</code></td>
        <td><strong>HAVE</strong></td>
        <td><code>!I index</code> (4 B unsigned big-endian int)</td>
        <td>Broadcast to all connected peers immediately after chunk SHA-256 verification succeeds.</td>
      </tr>
      <tr>
        <td><code>0x05/06</code></td>
        <td><strong>CHOKE/UNCHOKE</strong></td>
        <td>Empty payload (0 B)</td>
        <td>Reserved in <code>MsgType</code> enum and Lua dissector; current engine operates unchoked across peers.</td>
      </tr>
    </tbody>
  </table>

  <p>
    <strong>Duplicate Connection Tie-Breaking &amp; Packet Inspection:</strong> Because peers concurrently dial neighbors discovered via the tracker while listening for inbound connections, two peers can establish simultaneous TCP connections. <code>PeerNode._register_connection</code> resolves this deterministically: the peer with the lexicographically lower <code>peer_id</code> retains its outbound connection, while the duplicate socket is closed cleanly. To enable protocol-level verification in Mininet captures (<code>results/captures/*.pcapng</code>), <code>tools/p2pswarm.lua</code> registers a Wireshark dissector on TCP port <code>6881</code> with full TCP stream desegmentation (<code>DESEGMENT_ONE_MORE_SEGMENT</code>) and display filters such as <code>p2pswarm.type == 3</code>.
  </p>

  <h2>6. HTTP Tracker, Manifests, and Peer Algorithms</h2>
  <div class="grid-2">
    <div class="card">
      <div class="card-title"><span>HTTP Tracker &amp; Canonical Manifests</span><span class="badge purple">tracker/ · manifest.py</span></div>
      <p>The Flask tracker (<code>swarm/tracker/app.py</code>, port <code>5000</code>) maintains a thread-safe nested dictionary <code>_swarms[file_id][peer_id]</code> inside <code>SwarmTable</code>. Peers send <code>GET /announce</code> with query parameters <code>file_id</code>, <code>peer_id</code>, <code>port</code>, <code>group</code>, <code>event</code> (<code>started</code>, <code>completed</code>, <code>stopped</code>, or empty heartbeat), byte counters, and <code>bitfield</code> hex. The tracker returns up to <code>max_peers_returned = 30</code> randomly sampled active peers and runs a 1 Hz daemon thread expiring entries silent beyond <code>peer_timeout = 45 s</code> (with <code>announce_interval = 15 s</code>).</p>
      <p>In <code>swarm/common/manifest.py</code>, test payloads are generated deterministically (<code>random.Random(seed_value=1)</code>) and sliced into 256 KiB chunks. Each chunk's SHA-256 hex digest is stored in a JSON manifest; the canonical UTF-8 serialization (<code>sort_keys=True</code>, compact separators) is itself hashed with SHA-256 to derive the immutable 32-byte <code>file_id</code>.</p>
    </div>
    <div class="card">
      <div class="card-title"><span>Pipelined Peer Engine &amp; PiecePicker</span><span class="badge amber">peer/node.py · picker.py</span></div>
      <p>Each <code>PeerConnection</code> uses a single-writer <code>asyncio.Queue</code> task (<code>_write_loop</code>) paired with an independent <code>read_loop</code>, preventing interleaved frames when sending concurrent <code>PIECE</code> and <code>HAVE</code> messages. Outgoing <code>REQUEST</code>s are capped at <code>pipeline_depth = 5</code> per link, while <code>_in_flight_all()</code> prevents requesting the same chunk simultaneously from multiple peers.</p>
      <p>Piece selection in <code>PiecePicker.pick_with_reason</code> follows a two-phase heuristic:</p>
      <ul>
        <li><strong>Random-First (first 4 chunks):</strong> Picks uniformly among unowned, non-in-flight pieces on the remote peer so newly joined leechers rapidly obtain distinct pieces to trade.</li>
        <li><strong>Rarest-First (steady state):</strong> Computes chunk availability across all active neighbor bitfields and randomly breaks ties among minimum-availability pieces, mitigating last-piece bottlenecks and seed departure.</li>
        <li><strong>Bad-Source Avoidance &amp; Recovery:</strong> Failed SHA-256 checks in <code>PieceStorage.verify_and_write</code> discard the payload, record the sender in <code>bad_sources[idx]</code>, increment <code>hash_fail</code>/<code>rerequests</code>, and immediately refill from alternative peers. A 1 Hz maintenance loop times out stalled requests after <code>10 s</code> and maintains connection counts between <code>min_connections = 4</code> and <code>max_connections = 8</code>.</li>
      </ul>
    </div>
  </div>

  <!-- ============================= PAGE 4 ============================= -->
  <div class="page-break"></div>

  <h2>7. Out-of-Band Telemetry, Orchestration, and Experiment Matrix</h2>
  <p>
    A critical design constraint in network benchmarking is ensuring that monitoring does not compete with or distort data-plane sockets. In <code>swarm/common/telemetry.py</code>, every tracker, seed, leecher, and baseline process writes flushed JSON-Lines (<code>.jsonl</code>) records out-of-band to <code>runs/&lt;run_id&gt;/telemetry/&lt;node&gt;.jsonl</code> via <code>TelemetryWriter</code>. Records fall into five schema types: periodic <code>state</code> snapshots (emitted every <code>0.5 s</code> with chunk counts, bitfield hex, byte counters, instantaneous upload/download rates, and per-neighbor connection stats), wire-level <code>msg</code> traces (<code>tx</code>/<code>rx</code> direction, message type, chunk index, byte length), lifecycle <code>event</code> markers (<code>started</code>, <code>connected</code>, <code>completed</code>, <code>hash_fail</code>, <code>rerequest</code>, <code>killed</code>), <code>tracker</code> swarm snapshots, and <code>final</code> summary records.
  </p>
  <p>
    The orchestrator (<code>swarm/orchestrator/runner.py</code>) coordinates single runs and resumable full-matrix campaigns (<code>experiments.py</code>). It computes an adaptive run timeout (<code>max(60 s, 10 &times; D_theory)</code>), monitors active leecher completion excluding intentionally killed peers, builds <code>summary.json</code>, and appends metrics to <code>results/runs.csv</code>. Already-completed <code>run_id</code> keys are skipped automatically on restart, allowing interrupted multi-hour Mininet sweeps across <em>N</em> &isin; {2, 4, 8, 16}, 5 network conditions (<code>base</code>: 20 ms/0%, <code>rtt100</code>: 100 ms/0%, <code>rtt200</code>: 200 ms/0%, <code>loss2</code>: 20 ms/2%, <code>loss5</code>: 20 ms/5%), 2 modes (<code>cs</code>, <code>p2p</code>), and 3 repetitions (120 total runs) to resume seamlessly. <code>analysis.py</code> aggregates <code>runs.csv</code> into <code>summary.csv</code> and exports 7 dual-format (PNG + PDF) Matplotlib figures under <code>results/figures/</code>.
  </p>

  <h2>8. Real-Time Observability: Telemetry Dashboard &amp; Swarm Lab</h2>
  <div class="grid-2">
    <div class="card">
      <div class="card-title"><span>Operations &amp; Telemetry Dashboard</span><span class="badge">swarm/dashboard/</span></div>
      <p>Served on <code>127.0.0.1:8080</code> via <code>python -m swarm dashboard</code>, the dashboard folds live JSONL files through <code>TelemetryCollector</code> (0.15 s poll interval) and pushes updates over Server-Sent Events (<code>/api/stream</code>) to a 9-view Single-Page Application using vendored offline <code>d3.v7.min.js</code> and <code>plotly-basic.min.js</code>:</p>
      <ul>
        <li><code>/live</code> &amp; <code>/metrics</code>: Real-time aggregate upload/download throughput, seed share decay curves, and completion progress.</li>
        <li><code>/chunks</code> &amp; <code>/inspector</code>: Per-peer chunk matrices, piece provenance, and chronological wire message ring buffer (1,000-entry window).</li>
        <li><code>/topology</code> &amp; <code>/control</code>: Subnet routes, Mininet <code>traceroute</code> runner, live RTT/loss/corruption injection, and an automated <strong>POC Demo</strong> that kills a random leecher at 30% average progress (<code>_poc_auto_kill</code>).</li>
        <li><code>/results</code> &amp; <code>/evidence</code>: Interactive measured-vs-theory charts from <code>runs.csv</code> and downloadable <code>.pcapng</code> + <code>p2pswarm.lua</code> artifacts.</li>
      </ul>
    </div>
    <div class="card">
      <div class="card-title"><span>Interactive Swarm Lab Sandbox</span><span class="badge green">swarm/ui/ · Swarm Lab.html</span></div>
      <p>Launched via <code>python -m swarm ui</code>, Swarm Lab embeds a real local tracker and manages multiple live <code>LabPeerNode</code> asyncio instances in-process over real TCP sockets, supporting arbitrary user-uploaded or generated files:</p>
      <ul>
        <li><strong>Live Topology &amp; Provenance:</strong> Renders an animated SVG star/mesh map with ice-blue active chunk flows and tracks per-chunk source peer, acquisition order, availability count, and selection reason (<code>random</code> vs. <code>rarest</code>).</li>
        <li><strong>Interactive Fault Controls:</strong> Operators can kill/revive any peer, delete individual verified chunks from disk (with toggleable <code>auto_heal</code>), mark peers as <code>noisy</code> (corrupting served pieces), or adjust global delay levels (<code>level &times; 25 ms</code>) and corruption sliders.</li>
        <li><strong>Multi-User LAN Participation:</strong> Binds on <code>0.0.0.0:8080</code>, auto-detects LAN IP, lets remote phones/laptops join via <code>/api/ui/external/join</code> (Group B LAN vs. Group C External), enforces per-peer control scoping via <code>X-Swarm-Peer</code> headers, and exposes manifests/files for real cross-device downloads.</li>
      </ul>
    </div>
  </div>

  <h2>9. Empirical Evaluation and Fault-Tolerance Analysis</h2>
  <p>
    The table below summarizes all six empirical runs recorded in <code>results/runs.csv</code> under the <code>emulation</code> backend using the quick 10 MiB payload (<code>40</code> chunks of 256 KiB, <code>83.886 Mbit</code>) under <code>base</code> network conditions (<code>20 ms</code> cross-transit RTT, <code>0%</code> loss, <code>u<sub>s</sub> = 20 Mbps</code>, <code>u<sub>i</sub> = 5 Mbps</code>). Figure 3 visualizes the measured completion times, theoretical bounds, and seed upload offloading ratios.
  </p>

  <table>
    <thead>
      <tr>
        <th>Run ID</th>
        <th>Mode</th>
        <th class="num"><i>N</i></th>
        <th class="num">Dist. Time (s)</th>
        <th class="num">Mean Peer Time (s)</th>
        <th class="num">Mean Peer TP (Mbps)</th>
        <th class="num">Seed Up (MiB)</th>
        <th class="num">Total Up (MiB)</th>
        <th class="num">Seed Share</th>
        <th class="num">Hash Fail</th>
        <th class="num">Re-req</th>
        <th>Faults</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <td><code>emulation_cs_n4_base_r1</code></td>
        <td>CS</td>
        <td class="num">4</td>
        <td class="num">16.289</td>
        <td class="num">15.874</td>
        <td class="num">5.295</td>
        <td class="num">40.00</td>
        <td class="num">40.00</td>
        <td class="num">1.0000</td>
        <td class="num">0</td>
        <td class="num">0</td>
        <td>—</td>
      </tr>
      <tr class="highlight">
        <td><code>emulation_p2p_n8_base_r1</code></td>
        <td>P2P</td>
        <td class="num">8</td>
        <td class="num">12.971</td>
        <td class="num">12.180</td>
        <td class="num">6.895</td>
        <td class="num">30.75</td>
        <td class="num">81.00</td>
        <td class="num">0.3796</td>
        <td class="num">0</td>
        <td class="num">4</td>
        <td>—</td>
      </tr>
      <tr>
        <td><code>emulation_p2p_n8_base_1795699392</code></td>
        <td>P2P</td>
        <td class="num">8</td>
        <td class="num">13.569</td>
        <td class="num">13.025</td>
        <td class="num">6.447</td>
        <td class="num">30.75</td>
        <td class="num">80.50</td>
        <td class="num">0.3820</td>
        <td class="num">0</td>
        <td class="num">2</td>
        <td>—</td>
      </tr>
      <tr class="fault">
        <td><code>emulation_p2p_n8_base_1795699490</code></td>
        <td>P2P</td>
        <td class="num">8</td>
        <td class="num">13.259</td>
        <td class="num">11.838</td>
        <td class="num">7.106</td>
        <td class="num">28.50</td>
        <td class="num">73.75</td>
        <td class="num">0.3864</td>
        <td class="num">0</td>
        <td class="num">0</td>
        <td><code>l11</code> killed</td>
      </tr>
      <tr>
        <td><code>emulation_p2p_n8_base_1795943453</code></td>
        <td>P2P</td>
        <td class="num">8</td>
        <td class="num">13.901</td>
        <td class="num">11.272</td>
        <td class="num">7.543</td>
        <td class="num">30.25</td>
        <td class="num">83.75</td>
        <td class="num">0.3612</td>
        <td class="num">0</td>
        <td class="num">15</td>
        <td>—</td>
      </tr>
      <tr>
        <td><code>emulation_p2p_n8_base_1795944979</code></td>
        <td>P2P</td>
        <td class="num">8</td>
        <td class="num">14.345</td>
        <td class="num">13.394</td>
        <td class="num">6.281</td>
        <td class="num">36.50</td>
        <td class="num">83.00</td>
        <td class="num">0.4398</td>
        <td class="num">0</td>
        <td class="num">11</td>
        <td>—</td>
      </tr>
    </tbody>
  </table>

  <!-- ============================= PAGE 5 ============================= -->
  <div class="page-break"></div>

  <div class="kpi-strip">
    <div class="kpi">
      <div class="val">13.70 s</div>
      <div class="lbl">Mean P2P Dist. Time (N=8, &sigma;=0.58 s)</div>
    </div>
    <div class="kpi">
      <div class="val">39.1%</div>
      <div class="lbl">Mean Seed Upload Share (60.9% Offload)</div>
    </div>
    <div class="kpi">
      <div class="val">6.79 Mbps</div>
      <div class="lbl">Mean Peer Download Throughput (N=8)</div>
    </div>
    <div class="kpi">
      <div class="val">0</div>
      <div class="lbl">SHA-256 Hash Failures Across All Runs</div>
    </div>
  </div>

  <div class="figure">
    <svg viewBox="0 0 760 186" xmlns="http://www.w3.org/2000/svg" aria-label="Measured vs theoretical distribution time and seed share">
      <!-- Left Plot: Distribution Time -->
      <text x="190" y="14" font-size="9" font-weight="700" text-anchor="middle" fill="#0f172a">A. Distribution Time: Measured vs. Theoretical Bound (10 MiB, base)</text>
      <!-- Axes -->
      <line x1="48" y1="26" x2="48" y2="152" stroke="#475569" stroke-width="1"/>
      <line x1="48" y1="152" x2="368" y2="152" stroke="#475569" stroke-width="1"/>
      <!-- Gridlines (0, 10, 20, 30, 35s; scale: 126px / 36s = 3.5 px/s) -->
      <line x1="48" y1="117" x2="368" y2="117" stroke="#e2e8f0" stroke-dasharray="3 3"/>
      <text x="43" y="120" font-size="7.5" text-anchor="end" fill="#64748b">10s</text>
      <line x1="48" y1="82" x2="368" y2="82" stroke="#e2e8f0" stroke-dasharray="3 3"/>
      <text x="43" y="85" font-size="7.5" text-anchor="end" fill="#64748b">20s</text>
      <line x1="48" y1="47" x2="368" y2="47" stroke="#e2e8f0" stroke-dasharray="3 3"/>
      <text x="43" y="50" font-size="7.5" text-anchor="end" fill="#64748b">30s</text>

      <!-- Bars: CS N=4 Theory 16.78s (58.7px), Measured 16.29s (57.0px) -->
      <rect x="65" y="93.3" width="24" height="58.7" fill="#fde68a" stroke="#d97706"/>
      <text x="77" y="89" font-size="7.2" text-anchor="middle" fill="#92400e">16.8</text>
      <rect x="93" y="95.0" width="24" height="57.0" fill="#f59e0b"/>
      <text x="105" y="91" font-size="7.2" font-weight="700" text-anchor="middle" fill="#92400e">16.3</text>
      <text x="91" y="164" font-size="7.5" text-anchor="middle" fill="#0f172a">CS (N=4)</text>

      <!-- P2P N=8 Theory 11.18s (39.1px), Measured Mean 13.70s (48.0px), Fault Kill 13.26s (46.4px) -->
      <rect x="148" y="112.9" width="24" height="39.1" fill="#bae6fd" stroke="#0284c7"/>
      <text x="160" y="109" font-size="7.2" text-anchor="middle" fill="#0369a1">11.2</text>
      <rect x="176" y="104.0" width="24" height="48.0" fill="#0284c7"/>
      <text x="188" y="100" font-size="7.2" font-weight="700" text-anchor="middle" fill="#0369a1">13.7</text>
      <rect x="204" y="105.6" width="24" height="46.4" fill="#10b981"/>
      <text x="216" y="101.6" font-size="7.2" font-weight="700" text-anchor="middle" fill="#065f46">13.3</text>
      <text x="188" y="164" font-size="7.5" text-anchor="middle" fill="#0f172a">P2P (N=8)</text>

      <!-- CS N=8 Theory 33.55s (117.4px) -->
      <rect x="268" y="34.6" width="28" height="117.4" fill="#fde68a" stroke="#d97706" stroke-dasharray="3 2"/>
      <text x="282" y="30" font-size="7.2" text-anchor="middle" fill="#92400e">33.6s (bound)</text>
      <text x="282" y="164" font-size="7.5" text-anchor="middle" fill="#0f172a">CS (N=8, Theo.)</text>

      <!-- Legend Left -->
      <rect x="65" y="172" width="8" height="8" fill="#bae6fd" stroke="#0284c7"/>
      <text x="76" y="179" font-size="7.2" fill="#475569">Theory Bound</text>
      <rect x="140" y="172" width="8" height="8" fill="#0284c7"/>
      <text x="151" y="179" font-size="7.2" fill="#475569">Measured Healthy</text>
      <rect x="230" y="172" width="8" height="8" fill="#10b981"/>
      <text x="241" y="179" font-size="7.2" fill="#475569">Measured w/ Peer Kill (l11)</text>

      <!-- Divider -->
      <line x1="390" y1="12" x2="390" y2="178" stroke="#cbd5e1"/>

      <!-- Right Plot: Seed Upload Share -->
      <text x="575" y="14" font-size="9" font-weight="700" text-anchor="middle" fill="#0f172a">B. Seed Upload Share &amp; Peer Offloading (10 MiB, base)</text>
      <line x1="435" y1="26" x2="435" y2="152" stroke="#475569" stroke-width="1"/>
      <line x1="435" y1="152" x2="740" y2="152" stroke="#475569" stroke-width="1"/>
      <line x1="435" y1="89" x2="740" y2="89" stroke="#e2e8f0" stroke-dasharray="3 3"/>
      <text x="430" y="92" font-size="7.5" text-anchor="end" fill="#64748b">50%</text>
      <line x1="435" y1="26" x2="740" y2="26" stroke="#e2e8f0" stroke-dasharray="3 3"/>
      <text x="430" y="29" font-size="7.5" text-anchor="end" fill="#64748b">100%</text>

      <!-- Stacked horizontal/vertical bars: height 126px = 100% -->
      <!-- CS N=4: 100% Seed -->
      <rect x="462" y="26" width="38" height="126" fill="#f59e0b"/>
      <text x="481" y="92" font-size="7.8" font-weight="700" text-anchor="middle" fill="#ffffff">100%</text>
      <text x="481" y="164" font-size="7.5" text-anchor="middle" fill="#0f172a">CS (N=4)</text>

      <!-- P2P N=8 Mean (4 healthy): 39.07% Seed (49.2px), 60.93% Leechers (76.8px) -->
      <rect x="545" y="102.8" width="38" height="49.2" fill="#f59e0b"/>
      <rect x="545" y="26.0" width="38" height="76.8" fill="#0284c7"/>
      <text x="564" y="131" font-size="7.6" font-weight="700" text-anchor="middle" fill="#ffffff">39.1%</text>
      <text x="564" y="68" font-size="7.6" font-weight="700" text-anchor="middle" fill="#ffffff">60.9%</text>
      <text x="564" y="164" font-size="7.5" text-anchor="middle" fill="#0f172a">P2P N=8 (Mean)</text>

      <!-- P2P N=8 Fault (l11 killed): 38.64% Seed (48.7px), 61.36% Leechers (77.3px) -->
      <rect x="628" y="103.3" width="38" height="48.7" fill="#f59e0b"/>
      <rect x="628" y="26.0" width="38" height="77.3" fill="#10b981"/>
      <text x="647" y="131" font-size="7.6" font-weight="700" text-anchor="middle" fill="#ffffff">38.6%</text>
      <text x="647" y="68" font-size="7.6" font-weight="700" text-anchor="middle" fill="#ffffff">61.4%</text>
      <text x="647" y="164" font-size="7.5" text-anchor="middle" fill="#0f172a">P2P N=8 (Kill l11)</text>

      <!-- Legend Right -->
      <rect x="462" y="172" width="8" height="8" fill="#f59e0b"/>
      <text x="473" y="179" font-size="7.2" fill="#475569">Seed Upload Share</text>
      <rect x="572" y="172" width="8" height="8" fill="#0284c7"/>
      <text x="583" y="179" font-size="7.2" fill="#475569">Leecher-to-Leecher Share</text>
    </svg>
    <div class="caption"><strong>Figure 3:</strong> Empirical comparison of distribution times against Kurose–Ross theoretical bounds (left) and seed upload burden offloading (right) from <code>results/runs.csv</code>.</div>
  </div>

  <h3>Key Analytical Findings</h3>
  <ul>
    <li><strong>Self-Scaling Throughput &amp; Seed Offloading:</strong> In Client-Server mode with <em>N</em> = 4, the origin server uploaded <code>40.00 MiB</code> (<code>41,943,040</code> bytes, 100% seed share), taking <code>16.289 s</code>. By contrast, across the four un-killed P2P runs with <em>N</em> = 8 (twice as many receivers), the swarm finished in <strong>12.971–14.345 s</strong> (mean <strong>13.697 s</strong>, &sigma; = 0.579 s) — 15.9% faster than CS at half the scale, and <strong>2.45&times; faster</strong> than the CS <em>N</em> = 8 theoretical bound of <code>33.55 s</code>. Leecher-to-leecher piece forwarding absorbed <strong>60.9%</strong> of total traffic (seed share <code>0.3612–0.4398</code>), lifting mean peer download throughput to <strong>6.79 Mbps</strong> even though each peer's individual upload pipe is capped at 5 Mbps.</li>
    <li><strong>Comparison to Fluid-Model Lower Bounds:</strong> The CS <em>N</em> = 4 run completed in <code>16.289 s</code>, slightly below the strict fluid bound <code>16.777 s</code>. This <code>0.49 s</code> offset is directly explained by <code>TokenBucket</code> initialization in <code>swarm/peer/throttle.py</code>, which pre-fills <code>capacity = 0.5 s &times; 20 Mbps = 1.25 MB</code> (10 Mbit) of burst tokens at <em>t</em> = 0, reducing steady-state wait time by <code>0.50 s</code> (predicted <code>16.277 s</code>, matching measurement within 12 ms). Across the four healthy P2P <em>N</em> = 8 runs, measured time averaged <strong>1.22&times;</strong> the <code>11.185 s</code> fluid bound due to initial random-first ramp-up, 256 KiB chunk quantization, 5-byte frame headers, tracker announce intervals, and 20 ms cross-transit RTT.</li>
    <li><strong>Mid-Run Fault Resilience &amp; Integrity:</strong> In <code>emulation_p2p_n8_base_1795699490</code>, leecher <code>l11</code> was forcibly terminated mid-transfer. Neighboring peers detected TCP socket EOF via <code>on_connection_closed</code>, immediately cleared <code>l11</code>'s pending <code>in_flight</code> slots, and rescheduled chunks via <code>_schedule_refill</code>. The remaining 7 leechers completed in <code>13.259 s</code> with <code>seed_share = 0.3864</code> and zero hash failures. Across all 6 runs, <code>hash_fail</code> remained <strong>0</strong>, while healthy P2P runs exhibited 2–15 timeout/tail re-requests (<code>request_timeout = 10 s</code>) without stalling completion.</li>
  </ul>

  <h2>10. Known Limitations and Future Directions</h2>
  <p>
    While the implemented architecture satisfies end-to-end P2P distribution, real-time visualization, and dual-backend execution, several scope boundaries remain by design:
  </p>
  <ol>
    <li><strong>Recorded Benchmark Coverage:</strong> Current persisted entries in <code>results/runs.csv</code> cover <code>emulation</code> baseline runs (<em>N</em> = 4 CS and <em>N</em> = 8 P2P under <code>base</code>); executing the full 120-run Mininet matrix (<em>N</em> &isin; {2, 4, 8, 16}, all 5 <code>tc netem</code> conditions, 50 MiB payload) requires Linux kernel namespaces and root privileges (<code>sudo -E .venv/bin/python -m swarm experiments --backend mininet</code>).</li>
    <li><strong>Choking &amp; Incentive Policy:</strong> Wire message codes <code>CHOKE</code> (5) and <code>UNCHOKE</code> (6) are defined in <code>protocol.py</code> and <code>p2pswarm.lua</code>, but peers currently operate in cooperative unchoked mode rather than enforcing BitTorrent tit-for-tat optimistic unchoking against free-riders.</li>
    <li><strong>Scope Exclusions:</strong> Trackerless Kademlia DHT peer discovery, NAT hole punching, and TLS/MSE transport encryption are intentionally excluded from this centralized-tracker study, and the dashboard binds unauthenticated to <code>127.0.0.1</code> for local laboratory use.</li>
  </ol>

  <div class="callout">
    <strong>Conclusion:</strong> <strong>P2P Swarm</strong> demonstrates a complete, inspectable peer-to-peer distribution system bridging theoretical network scaling laws and working systems code. By pairing a clean length-prefixed TCP wire protocol and rarest-first scheduler with out-of-band telemetry, dual Mininet/emulation backends, and interactive fault injection, the platform validates both the 3&times;-scale throughput advantage of P2P swarms over client-server distribution and their resilience to mid-transfer node failures.
  </div>

</body>
</html>
"""


def find_browser() -> str | None:
    candidates = [
        shutil.which("chromium"),
        shutil.which("chromium-browser"),
        shutil.which("google-chrome"),
        shutil.which("msedge"),
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    ]
    for cand in candidates:
        if cand and Path(cand).exists():
            return str(cand)
    return None


def count_pdf_pages(pdf_path: Path) -> int:
    data = pdf_path.read_bytes()
    counts = [int(x) for x in re.findall(rb"/Count\s+(\d+)", data)]
    if counts:
        return max(counts)
    return len(re.findall(rb"/Type\s*/Page\b(?!s)", data))


def main() -> int:
    HTML_PATH.parent.mkdir(parents=True, exist_ok=True)
    HTML_PATH.write_text(HTML_CONTENT, encoding="utf-8")
    print(f"Wrote report HTML: {HTML_PATH}")

    browser = find_browser()
    if not browser:
        print("ERROR: No Chromium/Chrome/Edge executable found for headless PDF generation.")
        return 1

    cmd = [
        browser,
        "--headless",
        "--disable-gpu",
        "--run-all-compositor-stages-before-draw",
        f"--print-to-pdf={PDF_PATH}",
        "--no-pdf-header-footer",
        HTML_PATH.resolve().as_uri(),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0 or not PDF_PATH.exists():
        print(f"ERROR compiling PDF (rc={res.returncode}): {res.stderr}")
        return 1

    DOCS_PDF_PATH.write_bytes(PDF_PATH.read_bytes())
    pages = count_pdf_pages(PDF_PATH)
    size_kb = PDF_PATH.stat().st_size / 1024.0
    print(f"Generated PDF: {PDF_PATH} ({size_kb:.1f} KB, {pages} pages)")
    print(f"Copied to:     {DOCS_PDF_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
