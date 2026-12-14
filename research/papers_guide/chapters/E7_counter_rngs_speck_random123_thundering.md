# Counter-based random number generation: The SIMON and SPECK Families of Lightweight Block Ciphers; Parallel Random Numbers: As Easy as 1, 2, 3; ThundeRiNG: Generating Multiple Independent Random Number Sequences on FPGAs
**Authors / venue / year:**
- (a) Speck: Ray Beaulieu, Douglas Shors, Jason Smith, Stefan Treatman-Clark, Bryan Weeks, Louis Wingers (US National Security Agency) · IACR Cryptology ePrint Archive 2013/404 · 2013
- (b) Random123: John K. Salmon, Mark A. Moraes, Ron O. Dror, David E. Shaw (D. E. Shaw Research) · SC '11 (International Conference for High Performance Computing, Networking, Storage and Analysis) · 2011
- (c) ThundeRiNG: Hongshi Tan, Xinyu Chen, Yao Chen, Bingsheng He, Weng-Fai Wong (National University of Singapore and others) · ICS 2021 (ACM International Conference on Supercomputing), arXiv 2105.09578 · 2021

**Link:** (a) https://luca-giuzzi.unibs.it/corsi/Support/papers-cryptography//speck-simon.pdf (a copy of the ePrint paper; ePrint page https://eprint.iacr.org/2013/404) · (b) https://users.cs.utah.edu/~hari/teaching/bigdata/random123sc11.pdf · (c) https://arxiv.org/pdf/2105.09578
**Read from:** full text for all three (for (a) the PDF text was partly garbled, so I matched labels to cipher families from context and verified the Speck32/64 test vector by running the round function myself; author lists are as commonly cited and were not all visible in the extracted text)

## The problem
Many hardware and parallel programs need lots of random numbers, from many places at once, and reproducibly:
- Monte Carlo simulations on thousands of GPU threads;
- many independent streams on one FPGA;
- in BitSieve, one Gumbel noise value per vocabulary entry for sampling.

Classic pseudo-random number generators (PRNGs) such as the Mersenne Twister or a linear congruential generator (LCG) are *sequential*: x_{n+1} = F(x_n). To give each parallel worker its own stream you must store a state per worker, seed them carefully so streams do not overlap or correlate, and you cannot jump straight to "the 1,000,000th number" cheaply. The three papers address this from three angles:
- **(a) Speck** is a tiny block cipher designed for constrained hardware and microcontrollers. It is not an RNG paper, but a block cipher run in counter mode *is* a counter-based RNG, and Speck is cheap enough for an FPGA.
- **(b) Random123** formalises counter-based RNGs (CBRNGs) for parallel computing and proposes fast, statistically strong designs (Philox, Threefry, ARS).
- **(c) ThundeRiNG** asks how to make thousands of independent, high-quality streams on one FPGA without spending a multiplier or block RAM per stream.

## Background you need
- **Block cipher.** A keyed permutation E_K on fixed-size blocks: each key K gives a one-to-one mapping from n-bit inputs to n-bit outputs that looks random to anyone without K.
- **Counter (CTR) mode.** Encrypt a counter: output_n = E_K(n). Any n can be computed independently, in any order, in parallel. Because E_K is a bijection, the outputs over all 2^n counters are all distinct (period 2^n).
- **ARX design.** Ciphers built only from modular **A**ddition, **R**otation and **X**OR. Cheap in software and small in hardware (no S-box tables). Speck is ARX (the term is mine; the paper describes the operations and compares with Threefish).
- **Statistical test batteries.** TestU01's SmallCrush / Crush / BigCrush and PractRand run many tests looking for patterns. "Crush-resistant" (Random123's term) means passing all of them.
- **Independence of streams.** Two streams can each look random but be correlated with each other. For parallel use, you need *inter-stream* independence too.
- **LCG.** x_{n+1} = a·x_n + c mod m. Fast but weak alone; needs a multiplier.
- **xorshift.** A generator made from shifts and XORs of its state. Very cheap in hardware.

## Key idea in one paragraph
(a) Speck makes a 32-bit-block, 64-bit-key cipher out of 22 rounds of "rotate, add, XOR key, rotate, XOR", so one round is a 16-bit adder and some wires. (b) Random123 says: forget state; define the n-th random number as b_k(n), a keyed bijection of the counter, and choose b to be a *reduced-round* cipher-like function — strong enough to pass BigCrush with a safety margin, but much cheaper than a real cipher. Every thread then makes its own random numbers from (its key, its counter), with no shared state, and reproducibly. (c) ThundeRiNG instead shares one expensive LCG "root" across all streams and gives each stream a cheap private add-constant, permutation and xorshift decorrelator, so thousands of streams cost one multiplier in total.

## How it works — architecture and microarchitecture

### A. Speck32/64 (from the ePrint paper)
**Parameters.** Word size n = 16 bits; block = 2 words = 32 bits; key = m = 4 words = 64 bits; rotations α = 7, β = 2 (the paper uses α = 8, β = 3 for larger sizes); T = 22 rounds.

**Round function** on the two words (x, y) with round key k (S^j = rotate left by j; + = addition mod 2^16):

    x' = ( (x rotate-right 7) + y ) XOR k
    y' = (y rotate-left 2) XOR x'

The inverse uses modular subtraction.

**Key schedule.** Key words (l_2, l_1, l_0, k_0). For i = 0 … 20:

    l_{i+3}  = ( k_i + (l_i rotate-right 7) ) XOR i
    k_{i+1}  = (k_i rotate-left 2) XOR l_{i+3}

This is the round function itself with the round index i as the "key", so the same hardware can do both. It gives round keys k_0 … k_21.

**Test vector (paper's Appendix C):** key 1918 1110 0908 0100, plaintext 6574 694c, ciphertext a868 42f2. (I reproduced this in Python.)

**Hardware pipeline for counter mode.** Fully unrolled: 22 stages, each a 16-bit adder + XORs + fixed rotations (rotations are just wiring), with round keys precomputed into 22 registers. Output: one 32-bit random word per clock. Serial: one round per clock, 22 clocks per word, much smaller.

### B. Random123 (counter-based RNG framework)
1. **Definition.** x_n = b_k(n). If b is a bijection on p-bit integers the period is 2^p.
2. **Parallel use.** Give each thread or object a unique key (multistream) or a unique slice of counters (substream). The paper claims at least 2^64 streams each of period 2^128 or more. A thread can derive its stream from its ID and the time step, so nothing is stored or synchronised; computations can even be repeated redundantly on different processors and get identical random numbers. The one rule: never reuse a (key, counter) pair.
3. **Designs.**
   - **ARS-N:** N rounds of the AES round (uses the CPU's AES-NI instructions) with a simple key schedule. ARS-5 passes; ARS-4 does not; ARS-7 recommended.
   - **Threefry-N×W-R:** the Threefish ARX structure (add, rotate, XOR across words) with R rounds and no tweak. Minimum Crush-resistant: Threefry-2×64-13, 4×32-12, 4×64-12; Threefry-4×64-20 recommended for CPUs without AES-NI.
   - **Philox:** a multiply-based network. Each "S-box" takes a pair (L, R) and computes L' = mullo(R, M), R' = mulhi(R, M) XOR k XOR L (mullo/mulhi = low/high half of a full-width product). Constants include 0xD2511F53 and 0xCD9E8D57 for Philox-4×32. Minimum Crush-resistant: Philox-4×32-7, 2×64-6, 4×64-7; Philox-4×32-10 recommended on GPUs.
4. **Testing.** Each generator is run through at least 89 × 2^12 = 18,868 tests (44,786 p-values) across parallel stream patterns. "Crush-resistant" = zero failures. The paper reports that the Mersenne Twister and LCGs fail.

### C. ThundeRiNG (FPGA architecture)
1. **Root State Generation Unit (RSGU).** One shared 64-bit LCG (m = 2^64, a = 6364136223846793005, c = 54) makes one root state per clock. The DSP multiply has a 6-cycle latency, so it uses an "advance-6" recurrence with six interleaved state generators.
2. **Distribution.** The root state passes along a daisy chain of Sequence Output Units (SOUs), which keeps fan-out low (good for timing).
3. **Each SOU:**
   - **leaf state adder:** adds a unique constant h_i, so each SOU sees a shifted copy of the LCG;
   - **permutation unit:** a pipelined random rotation (the PCG idea from O'Neill), built from shift registers;
   - **decorrelator:** a private xorshift128 generator whose output is XORed in, breaking the correlation between the shifted LCG copies.
4. **Why it is cheap.** The only multiplier is in the shared root; each extra stream costs only LUTs and flip-flops. The paper proves pairwise (not mutual) independence (its Theorems 3.1 and 3.2).

## Worked example
*Speck32/64, first 3 rounds of the paper's test vector (computed by me, then checked against the full 22-round ciphertext a868 42f2):*
Round keys: k_0 = 0100, k_1 = 1512, k_2 = 617d (hex).
- **Round 0:** x = 6574, y = 694c.
  - x rotate-right 7 = e8ca; + y = e8ca + 694c = 15216 → mod 2^16 = 5216; XOR k_0 (0100) → x' = **5316**.
  - y rotate-left 2 = a531; XOR x' → y' = **f627**.
- **Round 1** (k_1 = 1512): (x, y) = **(37df, ef40)**.
- **Round 2** (k_2 = 617d): (x, y) = **(ccd2, 71d1)**.
- … after all 22 rounds: (a868, 42f2), matching the paper.

*Counter mode (illustrative, same key, counter split as high word → x, low word → y):* E(0) = c51f f5d8, E(1) = c2ea 3ef0, E(2) = cced 00cb. Consecutive counters give unrelated-looking outputs; any one can be computed without the others. For Gumbel noise, a few bits of each output could index a −log(−log u) ROM.

## Results the papers report
**(a) Speck32/64**
- ASIC at 100 kHz, area-minimised: the paper reports **580 GE** (gate equivalents) at **4.2 kbps**; its serialisation range goes 580/4.2, 642/8.3, 708/16.7, 822/33.3, up to **850 GE at 123.1 kbps**.
- ATmega128 microcontroller: 110 cycles/byte (424 bytes flash, 44 bytes SRAM) high-throughput; 140 cycles/byte with 0 bytes SRAM; 167 cycles/byte with 102 bytes flash.

**(b) Random123** (cycles per byte on one Xeon core / GB/s whole chip)
- Philox-4×32-7: CPU 2.4 cpB / 5.0 GB/s; NVIDIA GPU 3.9 cpB / 201.6 GB/s; AMD GPU 12.0 / 113.1.
- Philox-4×32-10: CPU 3.6 / 3.4; NVIDIA GPU 5.4 / 145.3; AMD GPU 17.2 / 79.1.
- Threefry-4×64-20: CPU 1.9 / 6.4; NVIDIA 15.0 / 52.8. ARS-5 (AES-NI): 0.7 cpB / 17.8 GB/s.
- Mersenne Twister for comparison: CPU 2.0 / 6.1; NVIDIA 43.3 / 18.3.
- The paper reports Philox-4×32-10 is as fast as the (non-Crush-resistant) XORWOW on GPUs.

**(c) ThundeRiNG** (Xilinx Alveo U250)
- Up to **2,048** instances; peak **20.95 Tb/s** (655 GSample/s of 32-bit samples).
- DSP use constant at about 0.52% of the device regardless of instance count; 0% BRAM; clock falls from 536 MHz to 355 MHz as instances increase.
- Passes BigCrush; PractRand no defects up to 8 TB (intra- and inter-stream). Pearson correlation between streams falls from 0.99764 (plain shifted LCG) to 0.00003 (full design).
- vs. FPGA designs: 87.08× over Li et al. and 55.9× over LUT-SR. vs. cuRAND on a Tesla P100: Philox-4×32 61.6 GSample/s (10.62× slower than ThundeRiNG).
- Case studies: π estimation 9.15× speedup and 26.63× power efficiency over GPU; Monte Carlo option pricing 2.33× and 6.83×.

## Limitations and open questions
- **Speck** was designed for encryption; its security has been debated publicly (general knowledge), but for an RNG only statistical quality matters. Its own paper does not test it as an RNG with BigCrush — that evidence would have to come from elsewhere or from Khalid's own tests.
- **Random123** reduced-round generators are *not* cryptographically secure; they target statistical quality. The (key, counter) uniqueness rule is the user's responsibility; the paper cites a real simulation error caused by reusing PRNG state after a checkpoint.
- **ThundeRiNG** proves only pairwise independence; mutual independence is not proven. Its LCG root needs a DSP multiplier and its frequency falls with many instances.
- None of the papers covers converting uniform bits into non-uniform distributions (like Gumbel) in hardware; that is a separate design step (ROM, piecewise approximation, etc.).

## What it means for BitSieve
- **Speck32/64 CTR is a Random123-style CBRNG.** BitSieve's Gumbel mode uses noise_i = ROM[ bits of Speck_K(counter) ]. Random123 gives the framework and the vocabulary to justify this: stateless, reproducible, and parallel; any slice can make the noise for any vocabulary index in any order. Set counter = (decode step, vocabulary index) and key = a per-session seed. This is exactly what FlashSampling (E4) relies on to make the tiled argmax exact.
- **Cost.** One Speck round is one 16-bit adder plus XORs; rotations are free wiring. A 22-stage unrolled pipeline is small in LUTs and gives 32 bits per clock. Philox would need 32 × 32 multipliers (DSPs) per round, which is why Speck is a good FPGA choice. ThundeRiNG shows the alternative (shared LCG + cheap per-stream decorrelators) when you need thousands of streams; BitSieve needs only one or a few, so a CBRNG is simpler.
- **Reduced rounds?** Random123 shows that reduced-round ciphers can still be Crush-resistant. Whether Speck with fewer than 22 rounds passes BigCrush is not reported in these papers; if Khalid wants to cut rounds, he must test it himself (e.g. TestU01 or PractRand on the hardware output). Keeping all 22 rounds avoids that question.
- **Uniqueness rule.** Never reuse a (key, counter) pair: make sure the step counter does not wrap within a session (with a 32-bit block, at V ≈ 150k tokens per step, 2^32 counters run out after about 28,000 steps — plan the counter split or rekey).
- **Verification.** Use the paper's test vector (1918 1110 0908 0100 / 6574 694c → a868 42f2) as the first RTL testbench check.

## Diagram
```mermaid
flowchart LR
  KEY["seed key<br/>64 bits"] --> KS["key schedule<br/>22 round keys"]
  CTR["counter<br/>step and vocab index"] --> R0["round 0<br/>ror7 add xor rol2 xor"]
  KS --> R0
  R0 --> R1["rounds 1 to 20<br/>same ARX cell"]
  KS --> R1
  R1 --> R21["round 21"]
  KS --> R21
  R21 -->|"32 random bits"| ROM["Gumbel ROM<br/>-log -log u"]
  ROM --> ADD["add to logit<br/>running argmax"]
  LCG["ThundeRiNG alternative<br/>shared LCG root"] --> SOU["per-stream adder<br/>permute and xorshift"]
```
