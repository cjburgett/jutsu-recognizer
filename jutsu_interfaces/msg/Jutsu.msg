# A completed jutsu sequence detected by the recognizer.
std_msgs/Header header  # stamp of the confirming sign / detection time
string name             # jutsu name, e.g. "fireball", "shadow_clone", "chidori"
string[] sequence       # ordered sign labels that completed this jutsu
float32 duration_sec    # seconds from first locked sign to completion
