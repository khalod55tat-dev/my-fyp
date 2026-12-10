"""Run 16 E3: end-to-end quality of the COMPLETE A3 decode path (first time every block is at spec at once):
N3.0 engine (hardware weight format) + §7.5 VU (fp32 RNE/FTZ, SFU ROMs, INT8 q/K/V, UINT8 P*s_v, 256-position blocks)
+ K smoothing (alpha 1) + final norm + two-pass LM head (uniform-S N3.0 screen, top-K, INT8 pass 2) + greedy over K.
Same text and scoring as Run-15 study.py: WikiText-2 tokens 3072-4607 (3 x 512) + numpy code tokens 0-511, positions 16..510,
KL(FP || variant) and top-1 (= FP argmax), NLL of the true next token. Teacher forcing; the layers use the Run-15 fp32-emulated
integer GEMV ("approx", relative error ~1e-7 vs exact; the exact path is E1/E2), the head is exact integer.
Head variants on the same spec h:  FPhead (= Run-15 B3, reproduction), I8full (full INT8 head, all 151 936 rows),
2P128 / 2P32 (two-pass head, merged logits = screen outside the K rows; top-1 = the hardware greedy token), screen only.
Also: FP argmax recall in the top-K, logit margin of FP-argmax disagreements (cf. Integer Alibi, arXiv 2608.13756).
usage: python3 sim/2026-12-10_run16_whole_token/e2e_quality.py   (~15 min, ~5 GB) -> e2e_results.json"""
import sys, os, json, time, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
R15 = f"{ROOT}/sim/2026-12-10_run15_vu_formats"; sys.path.insert(0, R15); sys.path.insert(0, HERE)
import hwlin as H, headspec as HS, importlib.util as IU
S15 = IU.module_from_spec(IU.spec_from_file_location('study15', f'{R15}/study.py')); S15.__spec__.loader.exec_module(S15)   # Run-15 study.py (run7 also has a study.py)
from hwlin import Q, V, A
F32 = np.float32; SKIP = 16; BT = 64


def lsm(z): z = np.asarray(z, np.float64); z = z - z.max(-1, keepdims=True); return z - np.log(np.exp(z).sum(-1, keepdims=True))


if __name__ == "__main__":
    t00 = time.time(); Q.load(f"{ROOT}/models/qwen3-0.6b"); S15.ksm(1.0); V.set_format("fp32", ksm=True); hq = HS.build()
    Su = np.full(HS.NV, hq["Su"][0], np.float16)
    res = {}; VAR = ["FPhead", "I8full", "2P128", "2P32", "screen"]
    for name, ids in S15.windows():
        t0 = time.time(); hf = Q.hidden(ids[None])[0]
        with np.errstate(all="ignore"): h, _ = H.hidden_spec(ids, H.lin_spec)
        hn = V.rmsnorm(h, Q.W["norm"]); print(name, "layers", round(time.time() - t0), flush=True)
        acc = {v: dict(kl=[], top1=[], nll=[]) for v in VAR}; acc["2P128"].update(rec=[], margin_dis=[], margin_all=[]); acc["2P32"]["rec"] = []
        acc["2P128"]["tok_eq_fphead"] = []; acc["2P128"]["tok_eq_i8"] = []
        for b0 in range(SKIP, len(ids) - 1, BT):
            pos = np.arange(b0, min(b0 + BT, len(ids) - 1)); n = len(pos)
            lf = lsm(hf[pos] @ Q.W["embed"].T); af = lf.argmax(1); tgt = ids[pos + 1]
            xq, sx = V.q8(hn[pos]); tr = H.tiers(xq, 1024); tiers = tr[1].astype(int) + tr[0].astype(int)
            y = HS.screen(xq, tiers); y8 = HS.pass2_all(xq)
            for i in range(n):
                p = pos[i]; L = {}
                L["FPhead"] = lsm(hn[p] @ Q.W["embed"].T)
                L["I8full"] = lsm(V.final_scale(y8[:, i], sx[i], hq["S"]).astype(np.float64))
                scr = V.final_scale(y[:, i], sx[i], Su).astype(np.float64); L["screen"] = lsm(scr)
                tok = {}
                for KK in (128, 32):
                    rows, _ = A.topk_reference(y[:, i], None, KK)
                    z = V.final_scale(y8[rows, i], sx[i], hq["S"][rows])           # pass 2 = the same exact INT8 rows
                    m = scr.copy(); m[rows] = z; L[f"2P{KK}"] = lsm(m); tok[KK] = HS.greedy(z, rows)
                    acc[f"2P{KK}"]["rec"].append(int(af[i] in set(rows.tolist())))
                for v in VAR:
                    a = acc[v]; a["kl"].append(float((np.exp(lf[i]) * (lf[i] - L[v])).sum())); a["nll"].append(float(-L[v][tgt[i]]))
                    t1 = tok[int(v[2:])] if v.startswith("2P") else int(L[v].argmax()); a["top1"].append(int(t1 == af[i]))
                a = acc["2P128"]; a["tok_eq_fphead"].append(int(tok[128] == int(L["FPhead"].argmax()))); a["tok_eq_i8"].append(int(tok[128] == int(L["I8full"].argmax())))
                srt = np.sort(lf[i]); a["margin_all"].append(float(srt[-1] - srt[-2]))
                if tok[128] != af[i]: a["margin_dis"].append(float(lf[i][af[i]] - lf[i][tok[128]]))
        res[name] = {v: {k: (float(np.mean(x)) if len(x) else None) for k, x in a.items()} for v, a in acc.items()}
        res[name]["2P128"]["margin_dis_list"] = acc["2P128"]["margin_dis"]; res[name]["fp_top2_margin_median"] = float(np.median(acc["2P128"]["margin_all"]))
        res[name]["ppl"] = {v: float(np.exp(np.mean(acc[v]["nll"]))) for v in VAR}
        res[name]["sec"] = round(time.time() - t0)
        print(name, {v: (round(res[name][v]["kl"], 4), round(res[name][v]["top1"], 3)) for v in VAR}, round(time.time() - t0), flush=True)
        json.dump(res, open(f"{HERE}/e2e_results.json", "w"), indent=1)
    print("done", round(time.time() - t00))
