"""V89b. Positions are east of the principal storm meridian and latitudes are
planetographic, both in degrees. These are angular marks for an illustration.
Only the southern high cloud contribution changes.
"""


def mark(cloud, fan):
    # C1107013, 17, 21: short bright head, two uneven threads trailing west.
    # The leading head is about 35 degrees east of the small southern oval.
    cloud(-152.07, -30.44, 2.56, 0.57, 0.158, 0.019, -0.035, 0.62)
    cloud(-151.42, -30.21, 1.27, 0.388, 0.243, 0.029, -0.013, 0.49)
    cloud(-152.83, -30.66, 1.08, 0.295, 0.216, 0.079, 0.012, 0.47)
    cloud(-152.64, -30.05, 1.72, 0.164, 0.177, 0.05, -0.027, 0.35)
    cloud(-155.57, -30.39, 1.04, 0.202, 0.105, -0.052, 0.014, 0.39)
    cloud(-157.01, -30.31, 1.91, 0.255, 0.168, -0.082, 0.031, 0.35)
    cloud(-157.70, -30.96, 1.64, 0.154, 0.108, -0.006, 0.007, 0.30)
    cloud(-159.84, -30.09, 2.37, 0.127, 0.087, -0.067, 0.021, 0.47)
    cloud(-162.16, -29.70, 1.21, 0.111, 0.089, -0.093, 0.024, 0.37)
    fan(-152.19, -30.45, 0.018, 2.28, 0.404, 13, 0.144, -0.025)
    fan(-157.45, -30.43, -0.069, 2.27, 0.24, 6, 0.091, -0.015)
    # Smaller isolated fleck, about 10 degrees east of the oval.
    cloud(-177.43, -41.24, 1.46, 0.53, 0.151, 0.058, -0.067, 0.66)
    cloud(-177.76, -41.45, 0.86, 0.34, 0.241, -0.032, 0.042, 0.48)
    cloud(-176.31, -40.98, 0.78, 0.21, 0.142, 0.102, -0.013, 0.47)
    cloud(-174.39, -41.18, 1.91, 0.172, 0.086, 0.10, -0.025, 0.48)
    fan(-177.6, -41.12, 0.029, 1.85, 0.361, 7, 0.116, -0.033)
    # Modest extra light from the wisps already inside D2. No change to the oval.
    cloud(171.57, -53.94, 1.42, 0.36, 0.093, 0.15, -0.015, 0.64)
    cloud(173.3, -53.65, 1.98, 0.21, 0.114, 0.065, -0.017, 0.52)
    cloud(174.36, -54.17, 1.21, 0.149, 0.088, -0.04, -0.041, 0.34)
    fan(173.33, -53.97, 0.06, 2.47, 0.39, 7, 0.078, 0.012)
