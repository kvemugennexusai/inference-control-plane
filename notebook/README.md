# notebook/

`part5_queue.ipynb` (built in M8) pulls from Prometheus (`http://localhost:9090/api/v1/query_range`) and answers DESIGN.md §5 with live scrapes:
our queue vs vLLM waiting, waiting/running/preempted, queue depth by pod under each mix, prefix cache on vs off, aborts and ghosts, ramp after return.
