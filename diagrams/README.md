# Diagrams

The final version of each figure (56). `python3 tools/drawio/pack_final.py` packs them into a zip with a PDF album.
When a new figure replaces an old one, update the lists in that script; it rewrites this page.

## 1. Near-memory architecture (current direction)

| Figure | File | Note |
|---|---|---|
| Same engine at the host or at the memory | [R38_1_Placement_Storyboard_F1](daily/R38_1_Placement_Storyboard_F1.png) |  |
| One BitSieve unit per rank or DIMM | [R39_1_NM2_Rank_Units_Hierarchy_F2](daily/R39_1_NM2_Rank_Units_Hierarchy_F2.png) | The 8-unit result is 344.9 tok/s after Run 42; the figure shows 341. |
| A4 draft: host side, memory side and the packets between them | [R40_1_A4_Host_Memory_Split_F6](daily/R40_1_A4_Host_Memory_Split_F6.png) | Draft architecture, not approved yet. |
| Tile height in the RTL | [R41_1_Tile_Height_RTL_F6](daily/R41_1_Tile_Height_RTL_F6.png) |  |
| Tile height in the KV260 board layer | [R43_1_Board_Layer_Tile_Height_F6](daily/R43_1_Board_Layer_Tile_Height_F6.png) |  |
| Speed model calibrated against the RTL | [R42_1_Model_RTL_Calibration_F4](daily/R42_1_Model_RTL_Calibration_F4.png) |  |
| Shared-fetch engine: one weight read for K tokens | [A5_1_Shared_Fetch_Engine_F6](daily/A5_1_Shared_Fetch_Engine_F6.png) | Draft architecture (A5). Its dense INT4 numbers are for plain codes; see R53.1. |
| LM head by word clusters, with hints from the text | [R49_1_Text_Hints_Head_F1](daily/R49_1_Text_Hints_Head_F1.png) | Part of A5. |
| Guessed words count less in the shared read | [R50_1_Guess_Weights_F1](daily/R50_1_Guess_Weights_F1.png) | Part of A5. |
| Reading the prompt: bits per layer, late layers only store K and V | [R51_1_Prompt_Pass_F3](daily/R51_1_Prompt_Pass_F3.png) | Part of A5. |
| Column choice or dense 4-bit read: where each one is faster | [R53_1_Steered_Or_Dense_F6](daily/R53_1_Steered_Or_Dense_F6.png) | Part of A5, newest. |
| Quality and speed of the board formats against plain and tuned INT4 (chart) | [R52_1_board_quality](daily/R52_1_board_quality.png) | One word per read. |
| Weight codes rounded for the way they are read | [R47_1_Read_Aware_Codes_F4](daily/R47_1_Read_Aware_Codes_F4.png) | Offline step of A5. |
| Why four tokens need the precision ladder | [A5_2_Why_The_Ladder_F1](daily/A5_2_Why_The_Ladder_F1.png) | Real activations. |

## 2. System overview (main set)

| Figure | File | Note |
|---|---|---|
| SoC on the KV260 | [S1v2_SoC_KV260_F6](solid_v2/S1v2_SoC_KV260_F6.png) | Outdated labels: scratchpad is 64 KB (not 32), partial y is 36 b (not 32), 16 counters (not 9), 16 reads outstanding. |
| What crosses the memory wall | [S2v2_Storyboard_KV260_F1](solid_v2/S2v2_Storyboard_KV260_F1.png) | Outdated: the LM head now uses the S2.0 screen with K = 512; the full token is 62.2 tok/s. |
| Engine microarchitecture | [S3v2_Engine_KV260_F6](solid_v2/S3v2_Engine_KV260_F6.png) | Outdated labels: one 24-b accumulator (not two of 20 b), 36-b reduce (not 32), 16 counters (not 9). |
| Budget-exact tiering | [S4v2_Tiering_KV260_F5](solid_v2/S4v2_Tiering_KV260_F5.png) |  |
| DRAM layout, from the controller to one lane | [S5v2_DRAM_Layout_KV260_F2](solid_v2/S5v2_DRAM_Layout_KV260_F2.png) |  |
| Plan once, replay per tile | [S6v2_Replay_KV260_F4](solid_v2/S6v2_Replay_KV260_F4.png) | Plan RAM is now 4 128 entries (figure: 4 096). |
| Lane and scale stage with a worked example | [S7v2_Lane_Scale_F6](solid_v2/S7v2_Lane_Scale_F6.png) | Outdated: the RTL has one 24-b accumulator (16 acc0 + acc1) instead of two. |
| Programming model: instructions, descriptor, command list | [S8v2_ProgModel_KV260_F6](solid_v2/S8v2_ProgModel_KV260_F6.png) | Outdated: LM head screen is S2.0 with K = 512 (figure: N3.0, K = 128); 16 counters. |
| Offline tool flow | [S9v2_Toolflow_F4](solid_v2/S9v2_Toolflow_F4.png) |  |
| Bytes and time per token (chart) | [S10v2_Bytes_Time_KV260_chart](solid_v2/S10v2_Bytes_Time_KV260_chart.png) | Outdated: the design point is 62.2 tok/s with the newer LM head (figure: 57.9). |

## 3. Engine blocks as built in RTL

| Figure | File | Note |
|---|---|---|
| Front-end and planner | [R19_1_RTL_Frontend_Planner_F6](daily/R19_1_RTL_Frontend_Planner_F6.png) |  |
| Dispatcher, address generator, router, stream merge | [R20_1_RTL_Replay_AGU_Router_F6](daily/R20_1_RTL_Replay_AGU_Router_F6.png) |  |
| Dispatch order: largest unit first | [R26_1_Matrix_Tail_Dispatch_F1](daily/R26_1_Matrix_Tail_Dispatch_F1.png) |  |
| Lanes, scale drain and reduce | [R21_1_RTL_Lanes_Drain_Reduce_F6](daily/R21_1_RTL_Lanes_Drain_Reduce_F6.png) |  |
| Update: one-adder lane pipeline | [R33_1_Review_Fixes_Lane_Pipeline_F6](daily/R33_1_Review_Fixes_Lane_Pipeline_F6.png) | Latest change to the lanes; read with the figure before it. |
| Control and complete engine (bs_core) | [R22_1_Ctrl_Core_Top_F6](daily/R22_1_Ctrl_Core_Top_F6.png) |  |
| Update: six corner-case fixes in bs_core | [R23_1_Astra_Port_Fixes_F6](daily/R23_1_Astra_Port_Fixes_F6.png) | Latest change to bs_core; read with the figure before it. |
| fp16 Y writer at the reduce output | [R46_1_fp16_Y_Writer_F6](daily/R46_1_fp16_Y_Writer_F6.png) |  |
| Update: a job no longer depends on the job before it | [R44_1_Job_State_Search_F4](daily/R44_1_Job_State_Search_F4.png) |  |

## 4. LM head

| Figure | File | Note |
|---|---|---|
| Method: cheap screen, then exact refine | [R17_1_Head_Screen_Zoom_F2](daily/R17_1_Head_Screen_Zoom_F2.png) |  |
| Complete two-pass head in one descriptor | [R32_1_TwoPass_Head_One_Descriptor_F6](daily/R32_1_TwoPass_Head_One_Descriptor_F6.png) |  |
| Top-K tracker | [R27_1_TopK_Tracker_RTL_F6](daily/R27_1_TopK_Tracker_RTL_F6.png) |  |
| Gumbel noise unit | [R28_1_Gumbel_Noise_Unit_RTL_F6](daily/R28_1_Gumbel_Noise_Unit_RTL_F6.png) |  |
| Update: reduce, noise unit and tracker without a long ready path | [R35_1_LMHead_Ready_Chain_F6](daily/R35_1_LMHead_Ready_Chain_F6.png) | Latest change to the noise unit and the reduce. |
| Refine unit (pass 2) | [R31_1_LMHead_Pass2_Refine_F6](daily/R31_1_LMHead_Pass2_Refine_F6.png) |  |
| Update: pipelined final stage of the refine unit | [R36_1_Refine_StageB_Pipeline_F6](daily/R36_1_Refine_StageB_Pipeline_F6.png) | Latest change to the refine unit. |
| Sampling choice and trace log | [R18_1_Gumbel_S2_Trace_F5](daily/R18_1_Gumbel_S2_Trace_F5.png) |  |
| Refine without a row copy (A7-Lite option) | [R14_2_Block_Refine_Zoom_F2](daily/R14_2_Block_Refine_Zoom_F2.png) | For the secondary board; the RTL rejects this mode. |

## 5. RISC-V control

| Figure | File | Note |
|---|---|---|
| PicoRV32 firmware drives the engine | [R24_1_PCPI_Firmware_SoC_F6](daily/R24_1_PCPI_Firmware_SoC_F6.png) |  |
| Firmware runs the complete LM head | [R34_1_Firmware_OneDescriptor_Head_F6](daily/R34_1_Firmware_OneDescriptor_Head_F6.png) |  |

## 6. Vector unit and whole token (paused since 24 Dec)

| Figure | File | Note |
|---|---|---|
| One decode step and the KV cache path | [R11_1_Decode_Step_VU_KV_F6](daily/R11_1_Decode_Step_VU_KV_F6.png) | Outdated numbers: 57.9 tok/s is now 62.2. |
| Vector unit number formats | [R15_1_VU_Bit_Exact_F6](daily/R15_1_VU_Bit_Exact_F6.png) |  |
| RMSNorm block in RTL | [R37_1_VU_RMSNorm_Lanes_F6](daily/R37_1_VU_RMSNorm_Lanes_F6.png) |  |
| One token through the whole path | [R16_1_Whole_Token_F3](daily/R16_1_Whole_Token_F3.png) | Uses the older LM head setting (N3.0 screen, K = 128). |

## 7. Studies and verification

| Figure | File | Note |
|---|---|---|
| Research overview: objectives and phases | [Z1_Research_Overview](daily/Z1_Research_Overview.png) | Outdated: shows the A7-Lite board and a 2-bit tier that was dropped. No newer version exists. |
| Weight formats and tier sets compared | [D2_1_TierSets_Composite](daily/D2_1_TierSets_Composite.png) |  |
| GRINQH on a GPU against BitSieve | [R5_1_Storyboard_GRINQH_vs_BitSieve](daily/R5_1_Storyboard_GRINQH_vs_BitSieve.png) | The BitSieve side shows the A7-Lite board. |
| Qwen3-0.6B: which matrices are sensitive | [R6_1_Qwen3_Layer_Stack_F3](daily/R6_1_Qwen3_Layer_Stack_F3.png) |  |
| Qwen3-0.6B: bits per layer | [R7_1_Qwen3_Layer_Plan_F3](daily/R7_1_Qwen3_Layer_Plan_F3.png) |  |
| Verification kit | [R12_1_Verification_Harness_F6](daily/R12_1_Verification_Harness_F6.png) |  |
| Formal checks | [R25_1_AQED_Formal_Loop_F4](daily/R25_1_AQED_Formal_Loop_F4.png) |  |
| Formal check: nothing survives a start | [R45_1_Nothing_Survives_Start_F5](daily/R45_1_Nothing_Survives_Start_F5.png) |  |

## Replaced

| Older figure | Now |
|---|---|
| Fig1 to Fig7 (proposal, 28 Nov) | folder 2 |
| Arch1, Arch2, Ckt1 to Ckt5 (28 Nov) | folder 2 |
| S1 to S10, first version (5 Dec) | folder 2, version 2 of each |
| Z2 Fetch plan dataflow | 2-02, 2-06 |
| Z3 Microarchitecture | 2-03, 2-07 |
| D2_2 Nested tier decision | 2-04 |
| R3_1 DRAM hierarchy (DDR3) | 2-05 |
| R4_1 Layer stack, GPT-2 | 7-04, 7-05 |
| R4_2 Budget allocator loop | 2-09 |
| R5_2 Footprint-capped plans, GPT-2 | 7-05 |
| R8_1 Golden vector loop | 7-06 |
| R9_1 Cycle model | 1-06, 2-10 |
| R10_1 First two-pass LM head | 4-01, 4-02 |
| R13_1 First sampling study | 4-08 |
| R14_1 Gumbel unit before RTL | 4-04 |
| R29_1 LM head pass 1 only | 4-02 |
| R30_1 Firmware, pass 1 only | 5-02 |
| R48_1 Word-cluster head without hints | R49_1 |

The numbers are the ones in the zip: folder, then position in the lists above. `reference_formats/` holds the style samples F1 to F6.
