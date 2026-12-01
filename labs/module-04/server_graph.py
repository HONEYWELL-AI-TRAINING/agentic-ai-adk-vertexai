# server_graph.py: the graph Agent Server loads; the server injects its own checkpointer (Module 4 guide §7.2)
from incident_graph import builder

graph = builder.compile()                            # no checkpointer here: the deployment supplies it
