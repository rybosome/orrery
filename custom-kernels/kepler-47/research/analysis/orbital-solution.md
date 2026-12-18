# From a light curve to five moving bodies

Adopt [Orosz et al. 2019](../sources.md), Table 7. The Kepler profiles, spot-corrected stellar eclipse times and velocities constrain one photodynamical solution. The 2012 fit omits d and much of the observing span. Catalog means and the marginal distributions in Figures 10 onward cannot preserve phase correlations. The 2019 release gives two independent representations at one date and a full model event list to test against.

## Orientation and dimensional checks

Read the [epoch snapshot](../results/states.csv) at BJD 2454965.000 in the system's barycentric frame. Table 7 prints au on the velocity rows. Section 5 specifies au/day, and the [independent reconstruction](check_solution.py) recovers these values with that unit. With solar masses and days, squaring 0.01720209895 gives G in **au³ per solar mass per day²**. The au² printed in the text would be dimensionally inconsistent.

For each [Table 8 orbit](../results/jacobi.csv), take the exterior body minus the center of mass of all preceding bodies, using their combined mass including the exterior body for the Kepler problem. In the perifocal plane use radius a(1−e²)/(1+e cos f) and velocity proportional to (−sin f, e+cos f). Rotate by argument of periastron, inclination and node, add the inner barycenter, then remove the final center of mass from positions and velocities. The largest component differences are 2.45×10⁻¹⁵ au and 2.78×10⁻¹⁶ au/day. Mass-weighted sums are below 2.1×10⁻¹⁸ in both source units times solar mass.

The listed M follows Kepler's equation. The last row labeled mean longitude actually equals **f + ω + Ω** modulo 360°, differing from M + ω + Ω by −2.554°, +0.568°, −2.410° and +1.187°. The check verifies the identity. Do not initialize from that last row.

Keep the right-handed axes. The binary's r × v pole is (0, −0.99997721, 0.00675069). All four poles point within 1.4° of −Y. The sky is XY and positive Z is nearer us. The sign gives B in front at primary eclipse, the observed planet order across A and the measured sign of A's receding velocity (−vz). The zero binary node fixes an arbitrary roll about the line of sight. There is no celestial position angle measurement here.

## The clock

BJD means barycentric Julian date in Figure 1. Section 2.1 explicitly uses SOC 9.0.3 and the minute correction absent in the earlier analysis. The [Kepler timing correction](../sources.md#dynamics-and-clock) identifies TDB as the appropriate scale. Treat the fit clock as BJD_TDB. Tables 1–3 and 10 subtract **2455000**, as do the numerical conjunctions of Table 5 despite its confusing plus sign. Tables 7 and 8 specify a full epoch. The epoch is −35 in reduced days, ET 295488000 s or 2009-05-13 11:58:53.815 UTC.

Table 1 does not specify a subscale for each spectrograph. Use its published BJD column in the model convention. As a diagnostic the [TESS script](tess.py) compares UT plus approximate geocentric barycentric delay using the FITS direction. HET/HJST differ by about 1800 or 2400 s and OHP by −177 to −199 s. The UT fields cannot establish a uniform shutter midpoint or TDB offset. Do not apply speculative corrections. A minute of timing error at 32 km/s amplitude and 7.45 days can change a velocity by about 0.02 km/s.

Use ET = (BJD − 2451545) × 86400 as the model label and the shared leap-seconds kernel for UTC. The Solar System barycenter is the **timing reference**. The spatial origin is Kepler-47's own center of mass. No Earth or interstellar delay is added. Only the event and spectroscopy calculations evaluate different emission times for each body. An instantaneous rendered alignment can therefore differ slightly from a received-light event.
