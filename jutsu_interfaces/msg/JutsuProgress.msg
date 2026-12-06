# Live progress while building toward a jutsu (drives the overlay).
std_msgs/Header header           # stamp of the latest update
string[] buffer                  # currently locked signs in order
string[] candidates              # jutsu names whose sequence still matches the buffer
float32 seconds_since_last_sign  # seconds since the last locked sign (timeout tracking)
