import os

# FAISS and torch each bring their own copy of OpenMP. With several threads, Python crashes when
# FAISS is imported before torch. One thread is safe whatever the order of the imports.
os.environ.setdefault("OMP_NUM_THREADS", "1")
