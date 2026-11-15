# PhysicsEngine.py
import core.variables as variables

class PhysicsEngine:
    def __init__(self):
        self.mass_tare_offset = 0.0
        self.sensor_offsets = [0.0, 0.0, 0.0]
        # Gain Tuning
        self.final_gain = 1.0

    def set_tare(self, p1, p2, p3):
        self.mass_tare_offset = self._calculate_mass(p1, p2, p3)
        self.sensor_offsets = [p1, p2, p3]
        print(f"[PHYSICS] Tared. Offset: {self.mass_tare_offset:.2f}")
        print(f"[PHYSICS] Sensor Offsets: P1={p1:.2f}, P2={p2:.2f}, P3={p3:.2f}")

    def compute_mass(self, p1, p2, p3):
        raw = self._calculate_mass(p1, p2, p3)
        return (raw - self.mass_tare_offset) * self.final_gain

    def _calculate_mass(self, p1: int, p2: int, p3: int) -> float:
        """
        Calibrated mass (g) for one sample, before taring.
          d_i  = p_i - FACTORY_OFFSETS[i]                      (zero-load code removed)
          x    = W1_LIN*d1 + W2_LIN*d2 + W3_LIN*d3             (stage 1, Linear Ridge)
          mass = CORR_A*x^2 + CORR_B*x + CORR_C                (stage 2, quadratic correction)
        Taring (compute_mass) subtracts the mass computed for the startup zero-load codes
        AFTER this nonlinear mapping; the order matters because the correction is quadratic.
        The higher-order W_*_SQ / W_*_CB / interaction terms are zero in the released model.
        """
        c = variables.Coeffs
        
        # 1. Remove Factory Bias (Get pure delta)
        d1 = p1 - variables.FACTORY_OFFSETS[0]
        d2 = p2 - variables.FACTORY_OFFSETS[1]
        d3 = p3 - variables.FACTORY_OFFSETS[2]
        
        # 2. Calculate Ridge
        raw_ridge = (c.W1_LIN * d1) + (c.W2_LIN * d2) + (c.W3_LIN * d3)

        # 3. Apply Quadratic Correction
        # Formula y = A*x^2 + B*x + C
        A = c.CORR_A
        B = c.CORR_B
        C = c.CORR_C
        corrected_mass = (A * raw_ridge**2) + (B * raw_ridge) + C
        return corrected_mass
    

    def compute_pressure_mmhg(self, mass_g):
        # Nominal contact pressure from normal force and a FIXED assumed contact area
        # (variables.FINGER_AREA_CM2). This is not arterial blood pressure.
        if mass_g < 0: return 0.0
        return (mass_g / variables.FINGER_AREA_CM2) * variables.MMHG_CONVERSION
    
    def compute_force_newtons(self, mass_g):
        return mass_g * 0.00980665

    def compute_center_cop(self, p1, p2, p3):
        """
        Normalised centering index used for the visual biofeedback (dimensionless, NOT mm).
        Inputs are raw 14-bit sensor codes; f_i are the tare-subtracted codes clipped at 0
        (no per-channel gain calibration is applied here).
        Sensor 1 lies on the -y axis and sensors 2/3 on the +y side, mirrored about y:
            y = (-1.0*f1 + 0.5*f2 + 0.5*f3) / sum(f) * S
            x = (0.775*f2 - 0.775*f3)       / sum(f) * S
        0.775 is an empirical lateral weight (the ideal 120 deg layout gives sin60 = 0.866);
        S = 5.0 is a display scale. Below 50 summed counts (~7 g) the index is reported as 0.
        The GUI treats the finger as centred when |x| < 0.15 AND |y| < 0.15 (a square window,
        see BPApp.py). Three normal-force channels cannot measure finger tilt or shear.
        """
        f1 = max(0, p1 - self.sensor_offsets[0])
        f2 = max(0, p2 - self.sensor_offsets[1])
        f3 = max(0, p3 - self.sensor_offsets[2])
        total = f1 + f2 + f3
        
        if total < 50: return {'x': 0, 'y': 0, 'total': 0}
        
        y_vec = (f1 * -1.0) + (f2 * 0.5) + (f3 * 0.5)
        x_vec = (f2 * 0.775) + (f3 * -0.775)
        S = 5.0 
        
        return {'x': (x_vec/total)*S, 'y': (y_vec/total)*S, 'total': total}
    