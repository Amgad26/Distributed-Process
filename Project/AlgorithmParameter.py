ALGORITHM_PARAMETERS = {
    "K-Means Clustering": [
        {
            "name": "Number of points",
            "type": "integer",
            "default": 100000,
            "minimum": 100,
            "maximum": 1000000
        },
        {
            "name": "Number of clusters (K)",
            "type": "integer",
            "default": 5,
            "minimum": 2,
            "maximum": 100
        },
        {
            "name": "Maximum iterations",
            "type": "integer",
            "default": 100,
            "minimum": 1,
            "maximum": 1000
        },
        {
            "name": "Random seed",
            "type": "integer",
            "default": 42,
            "minimum": 0,
            "maximum": 1000000
        },
        {
            "name": "Number of dimensions",
            "type": "integer",
            "default": 2,
            "minimum": 1,
            "maximum": 10
        },
        {
            "name": "convergence tolerance",
            "type": "float",
            "default": 0.0001,
            "minimum": 0.000001,
            "maximum": 1.0,
            "decimals": 6
        }
    ]
}

EXECUTION_PARAMETERS = [
    {
        "name": "Execution Mode",
        "type": "combo",
        "default": "Sequential",
        "options": ["Sequential", "Multi-Core", "Distributed"],
    },
    {
        "name": "Number of Workers",
        "type": "integer",
        "default": 1,
        "minimum": 1,
        "maximum": 100
    },
    {
        "name": "Chunk Size",
        "type": "integer",
        "default": 100,
        "minimum": 1,
        "maximum": 100000
    },
    {
        "name": "Task Scheduling",
        "type": "combo",
        "default": "Static",
        "options": ["Static", "Dynamic"]
    },
    {
        "name": "Number of Repetitions",
        "type": "integer",
        "default": 1,
        "minimum": 1,
        "maximum": 100
    },
    {
        "name": "Load Balancing",
        "type": "combo",
        "default": "Disabled",
        "options": ["Disabled", "Enabled"]
    },
    {
        "name": "Dask Fault Tolerance",
        "type": "combo",
        "default": "Disabled",
        "options": ["Disabled", "Enabled"]
    }
]
