"""
State Validation Framework

Validates propagated satellite states against reference data
and hardware measurements.
"""

import numpy as np
from dataclasses import dataclass
from datetime import datetime

from .propagator import StateVector


@dataclass
class ValidationResult:
    """Validation result for a single test"""
    test_name: str
    passed: bool
    error_magnitude: float
    error_description: str
    timestamp: datetime
    
    def __str__(self) -> str:
        status = "PASS" if self.passed else "FAIL"
        return f"[{status}] {self.test_name}: {self.error_description}"


class StateValidator:
    """Satellite state validation framework"""
    
    def __init__(self):
        self.results = []
    
    def validate_position_accuracy(
        self,
        computed_state: 'StateVector',
        reference_state: 'StateVector',
        threshold_m: float = 1000.0
    ) -> ValidationResult:
        """
        Validate position accuracy against reference
        
        Args:
            computed_state: Propagated state vector
            reference_state: Reference state vector
            threshold_m: Maximum acceptable error (meters)
        
        Returns:
            ValidationResult
        """
        # Compute position error
        pos_error = np.linalg.norm(
            computed_state.position - reference_state.position
        )
        
        passed = pos_error <= threshold_m
        
        result = ValidationResult(
            test_name="Position Accuracy",
            passed=passed,
            error_magnitude=pos_error,
            error_description=f"Position error: {pos_error:.2f} m (threshold: {threshold_m:.2f} m)",
            timestamp=datetime.now()
        )
        
        self.results.append(result)
        return result
    
    def validate_velocity_accuracy(
        self,
        computed_state: 'StateVector',
        reference_state: 'StateVector',
        threshold_mps: float = 10.0
    ) -> ValidationResult:
        """Validate velocity accuracy against reference"""
        vel_error = np.linalg.norm(
            computed_state.velocity - reference_state.velocity
        )
        
        passed = vel_error <= threshold_mps
        
        result = ValidationResult(
            test_name="Velocity Accuracy",
            passed=passed,
            error_magnitude=vel_error,
            error_description=f"Velocity error: {vel_error:.2f} m/s (threshold: {threshold_mps:.2f} m/s)",
            timestamp=datetime.now()
        )
        
        self.results.append(result)
        return result
    
    def validate_orbital_energy(
        self,
        state: 'StateVector',
        expected_semi_major_axis: float,
        tolerance_km: float = 10.0
    ) -> ValidationResult:
        """
        Validate orbital energy (semi-major axis)
        
        Args:
            state: State vector to validate
            expected_semi_major_axis: Expected semi-major axis (meters)
            tolerance_km: Tolerance in kilometers
        """
        # Calculate orbital energy
        GM = 3.986004418e14  # Earth's gravitational parameter (m^3/s^2)
        
        r = np.linalg.norm(state.position)
        v = np.linalg.norm(state.velocity)
        
        # Specific orbital energy
        energy = (v**2 / 2) - (GM / r)
        
        # Semi-major axis from energy
        a = -GM / (2 * energy)
        
        error = abs(a - expected_semi_major_axis)
        passed = error <= (tolerance_km * 1000)
        
        result = ValidationResult(
            test_name="Orbital Energy",
            passed=passed,
            error_magnitude=error,
            error_description=f"Semi-major axis error: {error/1000:.2f} km (tolerance: {tolerance_km:.2f} km)",
            timestamp=datetime.now()
        )
        
        self.results.append(result)
        return result
    
    def clear_results(self) -> None:
        """Clear all validation results"""
        self.results = []
    
    def generate_report(self) -> str:
        """Generate validation report"""
        report = "=" * 60 + "\n"
        report += "LEOSatNet Validation Report\n"
        report += "=" * 60 + "\n\n"
        
        total_tests = len(self.results)
        passed_tests = sum(1 for r in self.results if r.passed)
        
        report += f"Total Tests: {total_tests}\n"
        report += f"Passed: {passed_tests}\n"
        report += f"Failed: {total_tests - passed_tests}\n"
        
        if total_tests > 0:
            report += f"Success Rate: {100 * passed_tests / total_tests:.1f}%\n"
        
        report += "\n" + "-" * 60 + "\n"
        report += "Test Results:\n"
        report += "-" * 60 + "\n\n"
        
        for result in self.results:
            status = "✓ PASS" if result.passed else "✗ FAIL"
            report += f"{status} | {result.test_name}\n"
            report += f"  {result.error_description}\n"
            report += f"  Timestamp: {result.timestamp.strftime('%Y-%m-%d %H:%M:%S')}\n\n"
        
        return report
    
    def print_summary(self) -> None:
        """Print summary of validation results"""
        print(self.generate_report())
