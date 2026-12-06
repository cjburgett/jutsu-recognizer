# Per-frame hand sign classification from the vision node.
std_msgs/Header header  # stamp copied from the source camera frame (for latency)
string label            # sign name, e.g. "tiger", "ram", or "none"
float32 confidence      # classifier confidence in [0.0, 1.0]
string[] top_labels     # top-k label names for debugging
float32[] top_scores    # scores aligned with top_labels
