# GPU Diagnostic Report — Stock Market Prediction System

**Date:** 2026-11-24
**Project Root:** `D:\Share_market_predictor`
**Git Commit:** `faf6e3c` — audit: add NIFTY 50 baseline readiness audit reports and test suite
**Virtual Environment:** `.venv` (Python 3.14.7)

---

## 1. Hardware & Driver Information

| Component | Details |
|-----------|---------|
| **Primary GPU** | NVIDIA GeForce RTX 5050 Laptop GPU (8 GB VRAM) |
| **Integrated GPU** | AMD Radeon 780M |
| **NVIDIA Driver** | 617.14 (WDDM) |
| **CUDA UMD Version** | 13.4 (reported by driver) |
| **Bus ID** | `00000000:01:00.0` |
| **System RAM** | 15.6 GB total, ~4.7 GB available |
| **VRAM** | 8151 MiB dedicated |

> **Note:** CUDA UMD 13.4 is the *driver's* user-mode CUDA version compatibility. This does **not** confirm CUDA Toolkit 13.4 is installed. `nvcc` was not found on PATH.

### nvidia-smi Output (Idle)
```
GPU 0: NVIDIA GeForce RTX 5050 Laptop GPU
Memory: 0 MiB / 8151 MiB
Utilization: 0%
Temperature: 44°C
Power: 12W / 42W
Processes: None
```

### Device Query
```
GPU 0: NVIDIA GeForce RTX 5050 Laptop GPU (UUID: GPU-24c1b424-9537-65b0-0852-9dfc6072638b)
```

---

## 2. CUDA Compatibility

- **Driver CUDA Version:** 13.4 (UMD)
- **CUDA Toolkit (nvcc):** **Not found** on system PATH
- **PyTorch / TensorFlow CUDA:** Not tested (not in project scope)
- **Implication:** XGBoost/LightGBM GPU backends requiring CUDA Toolkit at build/link time may not function. Ollama/llama.cpp uses its own CUDA kernels bundled at runtime and **does not require** system CUDA Toolkit.

---

## 3. XGBoost GPU Status

| Item | Status |
|------|--------|
| **Version** | 3.4.1 |
| **CUDA Build Support** | Unknown (sklearn not installed to test `tree_method='gpu_hist'`) |
| **Blocker** | `sklearn` not installed in `.venv`; cannot verify `XGBRegressor(tree_method='gpu_hist')` instantiation |
| **Recommendation** | Install `scikit-learn` in `.venv` and re-test `tree_method='gpu_hist'` / `tree_method='gpu_hist'` with a synthetic dataset. If CUDA Toolkit absent, XGBoost will fall back to CPU. |

**Evidence:** Attempt to instantiate `XGBRegressor(tree_method='gpu_hist')` failed with "sklearn needs to be installed".

---

## 4. LightGBM GPU Status

| Item | Status |
|------|--------|
| **Version** | 4.7.0 |
| **GPU Build Support** | **Disabled** — "GPU Tree Learner was not enabled in this build. Please recompile with CMake option -DUSE_GPU=1" |
| **OpenCL/CUDA Backend** | Not available in installed wheel |
| **Blocker** | Pre-built wheel lacks GPU support. Requires recompilation from source with `-DUSE_GPU=1` and OpenCL/CUDA SDK. |
| **Recommendation** | For GPU acceleration, build LightGBM from source: `pip install --no-binary lightgbm lightgbm` with OpenCL headers and CUDA Toolkit present. |

**Evidence:** Direct training attempt with `device='gpu'` produced fatal error.

---

## 5. Ollama & Gemma 3 Offloading Status

### Models Available
| Model | Size | Quantization | Status |
|-------|------|--------------|--------|
| `gemma3:12b` | 8.1 GB (disk) / 8.9 GB (loaded) | Q4_K_M | **Loaded, GPU offloaded** |
| `gemma3:4b` | — | — | **Not installed** |

> **Note:** User specified "Gemma 3 4B installed" — only 12B is present. Per restrictions, 4B was **not downloaded**.

### Offloading Configuration (from `ollama ps`)
```
NAME        SIZE      PROCESSOR        CONTEXT    RUNNER     UNTIL
gemma3:12b  8.9 GB    39%/61% CPU/GPU  4096       llamacpp   4 minutes
```

- **GPU Layer Allocation:** 61% of layers on GPU (llama.cpp auto-detection)
- **VRAM Allocation (idle, model loaded):** 6232 MiB / 8151 MiB (76%)
- **Context Length:** 4096 (default, not full 131072)

---

## 6. Inference Benchmarks (Gemma 3 12B Q4_K_M)

### Test 1: Cold Start — "Count 1 to 100"
- **Time:** 71.43 s
- **Output:** ~100 tokens
- **Speed:** ~1.4 tokens/sec
- **GPU Utilization:** Not measured during this run (likely cold load overhead)

### Test 2: Warm — "Write a short poem about GPUs"
- **GPU SM Utilization (during generation):** 18–20%
- **GPU Memory Utilization:** 16–17%
- **Power Draw:** 15–16 W
- **Output:** ~80 tokens
- **Status:** GPU active

### Test 3: Controlled Warm Benchmark — 200-word essay prompt
- **Time:** 38.39 s
- **Estimated Tokens:** 224
- **Speed:** **5.84 tokens/sec**
- **GPU Offload:** 61% layers (confirmed via `ollama ps`)

### Resource Usage During Inference (Test 3)
| Metric | Value |
|--------|-------|
| VRAM Used | ~6232 MiB (stable) |
| GPU SM Util | 18–20% |
| GPU Mem Util | 16–17% |
| GPU Power | 15–16 W |
| System RAM | ~4.7 GB available pre-test |

---

## 7. Confirmed Acceleration vs CPU Fallback

| Component | GPU Acceleration | Evidence |
|-----------|------------------|----------|
| **XGBoost** | **Unverified** | sklearn missing; `gpu_hist` untested |
| **LightGBM** | **No** | Build lacks GPU support (`-DUSE_GPU=1` required) |
| **Ollama (llama.cpp)** | **Yes — Partial (61%)** | `ollama ps` shows 61% GPU layers; nvidia-smi dmon shows 18–20% SM utilization during generation; 5.84 tok/s |

> **Key Finding:** Ollama/llama.cpp **does utilize the RTX 5050** for Gemma 3 12B with 61% layer offload, achieving ~5.8 tok/s. This is a **confirmed GPU acceleration** path. The historical "poor performance with Gemma 3 12B" may have been due to lower offload % or CPU-only fallback in earlier Ollama versions.

---

## 8. Blockers & Recommendations

### Blockers
1. **LightGBM:** No GPU support in installed wheel. Requires source build with OpenCL/CUDA.
2. **XGBoost:** Cannot verify CUDA support without `scikit-learn` installed.
3. **CUDA Toolkit:** `nvcc` absent — limits compile-time GPU support for Python ML libs.
4. **Gemma 3 4B:** Not installed (user requested no download).

### Recommendations
| Priority | Action | Expected Impact |
|----------|--------|-----------------|
| **High** | Install `scikit-learn` in `.venv` and test XGBoost `tree_method='gpu_hist'` | Enable XGBoost GPU training if CUDA Toolkit present |
| **High** | Rebuild LightGBM from source with `-DUSE_GPU=1` (requires CUDA Toolkit + OpenCL headers) | Enable LightGBM GPU training |
| **Medium** | Install CUDA Toolkit 12.x (matching driver UMD 13.4 compatibility) | Unlock compile-time GPU support for XGBoost/LightGBM/custom ops |
| **Medium** | Pull `gemma3:4b` if 4B benchmark needed | Compare 4B vs 12B offload/speed on 8 GB VRAM |
| **Low** | Increase Ollama context length (`--ctx-size 131072`) for full model capability | Use full 128K context window |
| **Low** | Test with `OLLAMA_NUM_GPU=999` env var to force max offload | May push 12B closer to 100% GPU layers |

---

## 9. Summary Status Matrix

| Subsystem | GPU Status | Evidence Quality |
|-----------|------------|------------------|
| **NVIDIA Driver/RTX 5050** | ✅ Operational | Direct `nvidia-smi` |
| **CUDA Toolkit** | ❌ Missing | `nvcc` not found |
| **XGBoost GPU** | ❓ Untested (blocked by sklearn) | Build supports CUDA historically |
| **LightGBM GPU** | ❌ Disabled in wheel | Runtime fatal error |
| **Ollama GPU Offload** | ✅ Confirmed (61% layers) | `ollama ps` + `nvidia-smi dmon` + benchmarks |
| **Gemma 3 12B Speed** | ~5.8 tok/s (warm) | Controlled benchmark |

---

## 10. Next Steps (Awaiting Approval)

1. **Install `scikit-learn`** in `.venv` → test XGBoost `gpu_hist`.
2. **Install CUDA Toolkit 12.x** → rebuild LightGBM from source with GPU.
3. **Pull `gemma3:4b`** (if user approves) → benchmark 4B vs 12B on 8 GB VRAM.
4. **Test XGBoost/LightGBM smoke tests** with synthetic data on GPU (if enabled).

**No changes made to project files, database, or git history.** All diagnostics read-only.