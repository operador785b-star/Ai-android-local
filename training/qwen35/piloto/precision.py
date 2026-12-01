"""Selección CUDA y comprobación de memoria para el piloto LoRA."""
import torch


PRECISIONS = {"fp16": torch.float16, "bf16": torch.bfloat16}
FP16_SEQUENCE_LIMIT = 192
GIB = 2**30


def cuda_dtype(precision):
    if not torch.cuda.is_available():
        raise RuntimeError("Se necesita una GPU CUDA. Activa GPU en el entorno de ejecución de Colab.")
    if precision == "auto":
        precision = "bf16" if torch.cuda.is_bf16_supported(including_emulation=False) else "fp16"
    if precision == "bf16" and not torch.cuda.is_bf16_supported(including_emulation=False):
        raise RuntimeError("Esta GPU carece de BF16 nativo. En una T4, selecciona fp16.")
    if precision == "fp16" and torch.cuda.get_device_capability(0) < (7, 0):
        raise RuntimeError("El perfil FP16 requiere una GPU NVIDIA de capacidad de cómputo 7.0 o superior.")
    return PRECISIONS[precision]


def configure_cuda_math(dtype):
    torch.backends.cuda.matmul.allow_tf32=False
    if dtype == torch.float16:
        torch.backends.cuda.matmul.allow_fp16_reduced_precision_reduction=False


def memory(device, minimum_gib=0):
    free, total = torch.cuda.mem_get_info(device)
    if free < minimum_gib * GIB:
        raise RuntimeError(f"VRAM libre insuficiente: {free / GIB:.2f} GiB de {total / GIB:.2f} GiB. "
                           f"Se requieren {minimum_gib} GiB libres en esta etapa. "
                           "Reinicia la sesión o libera otros procesos en la GPU.")
    return dict(libre_bytes=free, total_bytes=total,
                pico_asignado_bytes=torch.cuda.max_memory_allocated(device),
                pico_reservado_bytes=torch.cuda.max_memory_reserved(device))


def make_scaler(device, dtype):
    if dtype == torch.float16:
        # Las proyecciones LoRA y AdamW mantienen su estado en FP32.
        return torch.amp.GradScaler(torch.device(device).type, init_scale=128.0)
    return None
