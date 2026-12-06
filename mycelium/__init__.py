"""Manual experiments in sealed learned memories and editable associations."""
import os
# Small linear solves must not spawn a workstation-wide BLAS thread pool.
for name in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[name] = '1'
