# A Parallel Algorithm for the Efficient Solution of a General Class of Recurrence Equations
**Authors / venue / year:** Peter M. Kogge and Harold S. Stone · IEEE Transactions on Computers, vol. C-22 · 1973 · **Link:** https://www.Gwern.net/doc/cs/algorithm/1973-kogge.pdf · **Read from:** full text (a scanned PDF with noisy OCR, so some symbols were garbled; the carry-lookahead adder section below is from general knowledge, as the 1973 paper is about recurrences in general, and I mark it as such)

## The problem
Many computations are *recurrences*: each result depends on the previous one. Examples: a running sum x_i = x_{i−1} + b_i; a first-order linear recurrence x_i = a_i·x_{i−1} + b_i (a digital IIR filter); Horner's rule for a polynomial x_i = x_{i−1}·z + b_i; a running maximum. Written as a loop, they take N sequential steps for N terms, which seems impossible to parallelise because step i needs step i−1.

Kogge and Stone ask: for which recurrences can N processors find all N results x_1 … x_N in about log2 N steps, and how?

## Background you need
- **Associativity.** An operator ∘ is associative if (a ∘ b) ∘ c = a ∘ (b ∘ c). Addition, multiplication, max, min, AND, OR are associative. Associativity is what lets you regroup a chain of operations into a balanced tree.
- **Prefix (scan).** Given b_1 … b_N and an associative ∘, the prefix results are y_i = b_1 ∘ b_2 ∘ … ∘ b_i for every i. A running sum is a prefix with ∘ = +.
- **Recursive doubling.** At step 1 each position combines itself with its neighbour 1 back; at step 2 with the position 2 back; at step 3 with 4 back; and so on. After step k, position i holds the combination of the 2^k elements ending at i. After ⌈log2 N⌉ steps it holds the whole prefix.
- **Carry-lookahead in adders (general knowledge).** Adding two binary numbers, bit i *generates* a carry if a_i AND b_i (g_i = 1) and *propagates* an incoming carry if a_i XOR b_i (p_i = 1). The carry out of bit i is c_i = g_i OR (p_i AND c_{i−1}) — a first-order recurrence. A ripple-carry adder evaluates it sequentially (N gate delays). Combining (g, p) pairs with (g_hi, p_hi) ∘ (g_lo, p_lo) = (g_hi OR (p_hi AND g_lo), p_hi AND p_lo), which is associative, turns carry computation into a prefix problem.

## Key idea in one paragraph
Kogge and Stone define a broad class of recurrences, x_i = f(b_i, g(a_i, x_{i−1})), where f is associative, g distributes over f, and g is "semi-associative" (there is a helper function h with g(x, g(y, z)) = g(h(x, y), z)). For any recurrence in this class, they show that a "recursive doubling" algorithm computes all N results in ⌈log2 N⌉ parallel steps with N processors. At each step every processor combines its current partial result with the partial result 2^{k−1} positions earlier, and also composes the coefficients (using h) so that the combined partial result is still in the same form. When this pattern is wired in hardware for binary addition, it becomes the Kogge–Stone parallel-prefix adder: log2 N levels, every bit gets its carry at the same time, and every node has fan-out of at most 2 — the fastest of the classic prefix networks, at the cost of the most wiring.

## How it works — architecture and microarchitecture

### 1. The class of recurrences (from the paper)
    x_i = f( b_i , g( a_i , x_{i-1} ) ),   i = 1 … N
Conditions:
1. f is associative.
2. g distributes over f: g(a, f(x, y)) = f(g(a, x), g(a, y)).
3. g is semi-associative: there is an h such that g(x, g(y, z)) = g(h(x, y), z).
Example: the linear recurrence x_i = a_i·x_{i−1} + b_i has f = +, g = ×, h = ×. Unrolling two steps: x_i = b_i + a_i·b_{i−1} + a_i·a_{i−1}·x_{i−2}. So the pair (A, B) = (a_i·a_{i−1}, b_i + a_i·b_{i−1}) describes "two steps at once" in exactly the same form as one step. That self-similarity is what makes doubling work.

### 2. The recursive doubling algorithm (the paper's "Algorithm A")
Each processor i keeps two registers, A(i) and B(i). Initially A(0)(i) = a_i and B(0)(i) = b_i. At step k = 1, 2, …, ⌈log2 N⌉, with distance δ = 2^{k−1}:

    B(k)(i) = f( B(k-1)(i) , g( A(k-1)(i) , B(k-1)(i - δ) ) )
    A(k)(i) = h( A(k-1)(i) , A(k-1)(i - δ) )

If i − δ < 1, the processor just keeps its value (there is nothing further back). The paper proves by induction (its Theorem 3) that after step k, B(i) holds the effect of the 2^k terms ending at i, so after ⌈log2 N⌉ steps B(i) = x_i (its corollary). Serial time is proportional to N; parallel time is ⌈log2 N⌉ steps with N processors. If there are only p < N processors, the paper runs the algorithm ⌈N/p⌉ times.

### 3. Extensions in the paper
- Table II lists more members of the class: min/max, polynomial evaluation (x_i = x_{i−1}·z + b_i, a parallel Horner's rule), and matrix state-variable forms.
- An m-th order recurrence can be rewritten as a first-order recurrence on m-element vectors (with m × m matrix coefficients). The paper says this reduces processors to N/m after set-up, with about ⌈log2(N/m)⌉ steps.
- The paper notes Sylvester (1853) knew recursive-doubling solutions to second-order linear recurrences.

### 4. Hardware mapping: the Kogge–Stone prefix network (general knowledge)
For a pure prefix (A not needed, e.g. sums or max), the algorithm becomes a network:
1. **Level 0:** inputs b_0 … b_{N−1} on N wires.
2. **Level k (k = 1 … log2 N):** for every i ≥ 2^{k−1}, a "black cell" computes out_i = in_i ∘ in_{i−2^{k−1}}. Wires with i < 2^{k−1} pass straight through ("buffer" cells).
3. **Output:** after log2 N levels, wire i holds the full prefix y_i.
Properties: depth log2 N; fan-out of each node at most 2; total operators N·log2 N − N + 1 (for N = 8: 7 + 6 + 4 = 17); long wires at the last level (span N/2). Other prefix networks trade these off: Brent–Kung uses about 2N operators but nearly twice the depth; Sklansky has log depth but high fan-out.

For an adder, each cell combines (g, p) pairs with the operator in the Background section. After the network, c_i = G_{i:0}, and the sum bit is s_i = p_i XOR c_{i−1}. In an FPGA, the vendor's carry chain is usually faster for plain addition, but a Kogge–Stone network is the standard way to do *other* scans (OR-scan, max-scan, count) in log depth.

## Worked example
*Illustrative (mine).* BitSieve-style selection mask over 8 columns, index 0–7:
sel = [1, 1, 0, 1, 1, 1, 0, 1]

**(a) Prefix sum (where does each kept column go after packing?)** ∘ = +.
- Level 1 (δ = 1): y_i = sel_i + sel_{i−1} → [1, 2, 1, 1, 2, 2, 1, 1]
- Level 2 (δ = 2): y_i = y_i + y_{i−2} → [1, 2, 2, 3, 3, 3, 3, 3]
- Level 3 (δ = 4): y_i = y_i + y_{i−4} → [1, 2, 2, 3, 4, 5, 5, 6]
Check: running sum of sel is 1, 2, 2, 3, 4, 5, 5, 6. Correct. A kept column i goes to output slot y_i − 1. Three levels for 8 inputs = log2 8.

**(b) Run finding with a max-scan.** A run starts at i if sel_i = 1 and sel_{i−1} = 0: starts at 0, 3, 7. Set v_i = i at a start, else −1: v = [0, −1, −1, 3, −1, −1, −1, 7]. ∘ = max.
- Level 1: [0, 0, −1, 3, 3, −1, −1, 7]
- Level 2: [0, 0, 0, 3, 3, 3, 3, 7]
- Level 3: [0, 0, 0, 3, 3, 3, 3, 7]
Now every selected column knows the start of its run (columns 3, 4, 5 → run starting at 3). A run ends where sel_i = 1 and sel_{i+1} = 0 (columns 1, 5, 7), giving runs [0–1], [3–5], [7] — i.e. three contiguous burst reads instead of six single reads.

## Results the paper reports
The paper is theoretical. It reports that recurrences in its class can be solved in ⌈log2 N⌉ steps with N processors, versus serial time proportional to N, and that an m-th order recurrence can be done with about N/m processors in about ⌈log2(N/m)⌉ steps after set-up. No measured hardware numbers were reported in the text I read.

## Limitations and open questions
- Work grows from N (serial) to about N·log2 N operations. On processors with fewer than N units, the extra work can cancel the gain.
- The class requires associativity and semi-associativity; recurrences that are not of this form (e.g. non-linear ones like x_i = x_{i−1}^2 + b_i) are not covered.
- Floating-point addition is not exactly associative, so regrouping can change rounding (a general-knowledge caveat, not discussed in the parts I could read).
- In hardware, Kogge–Stone has the most wires and long wires at the top level; area and routing congestion are its cost. On FPGAs, routing is often the real limit.

## What it means for BitSieve
- **Planner.** BitSieve's planner finds runs of selected columns with a log-depth parallel-prefix search. That is exactly this paper's recursive doubling applied to an OR-scan or max-scan over the selection mask (example (b)). Kogge & Stone is the primary citation for why it takes ⌈log2 N⌉ levels; Khalid can quote the level count and operator count for his mask width (e.g. a 64-wide mask: 6 levels).
- **Compaction.** A prefix sum over the mask (example (a)) gives each selected column its packed output address. Combined with run detection, the planner can emit (start, length, destination) burst descriptors.
- **Pipelining.** Each level is one stage of simple logic (a max or add plus a mux), so the network can be pipelined one level per clock for high Fmax on the KV260, with latency log2 N cycles and throughput one mask per cycle.
- **Choice of network.** If LUT or routing use is tight, Brent–Kung (≈2N cells, ≈2·log2 N depth) is the cheaper alternative; Khalid can justify Kogge–Stone by latency and fan-out, or Brent–Kung by area.
- **The same idea elsewhere.** Online-softmax merging (E1) and histogram scans (E3) are also associative reductions, so the same prefix machinery applies if they ever need to be parallelised.

## Diagram
```mermaid
flowchart LR
  IN["mask or values<br/>b0..b7"] --> L1["level 1<br/>combine with i-1"]
  L1 --> L2["level 2<br/>combine with i-2"]
  L2 --> L3["level 3<br/>combine with i-4"]
  L3 --> OUT["prefix y0..y7<br/>after log2 N levels"]
  OP["associative operator<br/>add, max, OR, g-p carry"] --> L1
  OP --> L2
  OP --> L3
  OUT --> RUN["run starts and ends<br/>packed addresses"]
  RUN --> DESC["burst descriptors<br/>start, length, dest"]
```
