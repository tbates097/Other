# Angular Measurement Accuracy: Single-Probe vs. Dual-Probe Simulation

This project provides a high-fidelity Python simulation to compare two methods for measuring angular displacement with linear capacitance probes:
1.  **Single-Probe Method**: Uses one probe and calculates the angle based on its distance from the center of rotation.
2.  **Dual-Probe (Differential) Method**: Uses two probes and calculates the angle based on the distance *between* them.

The simulation's primary goal is to demonstrate why the dual-probe method is often superior in a real-world scenario. Through a process of refining the model with empirical data, it clearly illustrates the critical trade-off between **random electronic noise** and **systematic geometric error**.

---
## The Core Problem: Geometric Uncertainty

The accuracy of any angle derived from a linear probe depends on the accuracy of the geometric parameters used in the calculation. This is often the weakest link in the measurement chain.

### Single-Probe Weakness 📐
The calculation is $\theta = d/R$, where `R` is the radius from the **center of rotation** to the probe. This point is often theoretical, invisible, and difficult to measure accurately. Any error in `R` introduces a systematic **gain error**, skewing every angle reading and making pass/fail decisions near a specification limit unreliable.

### Dual-Probe Strength ✅
The calculation is $\theta = \Delta d/L$, where `L` is the fixed distance *between the two probes*. This is a physical dimension between two accessible points that can be measured with very high precision. By relying on this well-known, stable dimension, this method virtually eliminates the large systematic gain error associated with the uncertain radius `R`.

---
## Simulation Details

The script `probe_simulation.py` runs two simulations. The second, more detailed simulation was tuned to match real-world hardware performance.

### 1. Static Accuracy (Incremental Motion)

This simulation demonstrates the effect of pure **gain error**. It shows how a 10 mm error in the assumed single-probe radius causes the measurement error to grow linearly as the true angle increases, while the dual-probe method remains highly accurate.

![Static Accuracy Plot](incremental_motion_error.png)

### 2. Dynamic Accuracy (In-Position Jitter)

This simulation models a realistic test of a system's in-position jitter against a tight specification. The simulation was tuned to match observed hardware behavior, using:
- A random (Gaussian) noise model to represent the true mechanical jitter.
- A probe electronic noise level calibrated to match an observed **~15 nm peak-to-peak** value from an oscilloscope capture.

The results are presented in a two-panel subplot for the clearest possible comparison.

![Final Jitter Comparison Plot](final_jitter_comparison_subplots.png)

### How to Interpret the Jitter Plot

This plot tells the complete story of the trade-offs between the two methods.

#### **Top Plot: Single-Probe Measurement (Red Trace)**
At first glance, this trace looks "better" because it's much less noisy. The red line appears thin and stable.
-   **The Danger:** This visual simplicity is deceptive. The plot only shows *random* noise. It **cannot** show the hidden *systematic gain error*. The entire red trace could be incorrectly scaled by several percent due to the uncertain radius `R`. A reading of `0.0048"` might in reality be `0.0052"`. For a pass/fail test, this makes the result untrustworthy.

#### **Bottom Plot: Dual-Probe Measurement (Green Trace)**
This trace looks "worse" because it's visibly much noisier. The green line is thick and fluctuates dramatically.
-   **The Advantage:** This visual noise is a more *honest* representation of the measurement's limits. The method's shorter baseline (`L`) and combination of two noise sources amplify the random electronic noise. However, this trace is **free from the large systematic gain error**. Its value is a fundamentally more accurate and trustworthy reflection of the true angle.

**Conclusion from the Plots:** You have a choice between a measurement that **looks clean but is potentially inaccurate** (Single Probe) and a measurement that **looks noisy but is fundamentally trustworthy** (Dual Probe). For high-stakes engineering and pass/fail decisions, the trustworthy measurement is superior.

---
## Underlying Assumptions & Verification

The conclusions of this simulation are based on standard principles of metrology. The key assumptions made are outlined below.

### Geometric & Mechanical Assumptions

* **Small Angle Approximation**: The simulation uses the formula displacement = radius × angle (in radians). This is the arc length formula. A probe actually measures the perpendicular distance, d = R · sin(θ). For the extremely small angles in this problem, which are on the order of tenths of an arcsecond, the difference between θ and sin(θ) is negligible (less than one part in ten billion).
    * **Verdict:** This assumption is highly valid and standard practice.

* **Perfectly Rigid Body**: We assume the fixture does not bend or deform under load or thermal changes. In reality, thermal expansion could alter `R` and `L`.
    * **Verdict:** This is a reasonable simplifying assumption. Interestingly, any uniform thermal expansion would likely make the dual-probe method more stable, as the separation `L` between two points on the same body is often more dimensionally stable than the distance `R` from a point on the body to an external center of rotation.

* **Perfect Probe Alignment**: We assume the probes are perfectly perpendicular to the direction of motion. Any angular misalignment would introduce a cosine error.
    * **Verdict:** A reasonable assumption. Again, the dual-probe method has a potential advantage here, as a shared misalignment angle between both probes would be partially canceled in the differential measurement.

### Electronic Noise Assumptions

* **Uncorrelated Noise**: This is the most important assumption. We assume the random noise from Probe 1 is completely independent of the noise from Probe 2.
    * **Verdict:** This is a reasonable assumption, but it hides one of the most powerful real-world advantages of the dual-probe method. If there is any noise that is common to both probes (e.g., from a shared power supply or ground fluctuations), the differential measurement perfectly cancels it out. This phenomenon, known as **Common-Mode Rejection**, is a massive benefit that isn't even captured in the simulation but makes the dual-probe method vastly superior in many noisy environments.

* **Gaussian Noise Distribution**: We assume the noise follows a perfect bell curve. This allowed us to relate the standard deviation (σ) to the peak-to-peak (P-P) value.
    * **Verdict:** A reasonable simplification. The simulation was tuned to match a real world observation, eliminating this as a concern.

---
## How to Run the Simulation

### Prerequisites
-   Python 3.x
-   `pip` package installer

### 1. Installation
Install the necessary Python libraries:
```bash
pip install numpy matplotlib