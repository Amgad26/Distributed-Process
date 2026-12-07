"""Splitting the data points into chunks (brief section 6.3).

A chunk is a pair (start, end) meaning points[start:end] ("end" is not included).
"Chunk size" here always means OUR chunk size: data points per task. It is not the
`chunksize` argument of multiprocessing.Pool.
"""


def make_chunks(n_points, chunk_size):
    """Chunks of `chunk_size` points; the last one may be smaller.

    make_chunks(10, 4)  -> [(0, 4), (4, 8), (8, 10)]
    make_chunks(10, 50) -> [(0, 10)]
    """
    if chunk_size < 1:
        raise ValueError("chunk_size must be at least 1")
    return [(start, min(start + chunk_size, n_points))
            for start in range(0, n_points, chunk_size)]
