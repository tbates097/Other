import numpy as np
import matplotlib.pyplot as plt

def calculate_flatness(positions, measurements, plot=True):
    """
    Calculate flatness by removing linear trend and centering data about zero.
    
    Parameters
    ----------
    positions : list or numpy.ndarray
        List of position values
    measurements : list or numpy.ndarray
        List of measurement values
    plot : bool, optional
        Whether to plot the results (default True)
        
    Returns
    -------
    dict
        Dictionary containing:
        - 'detrended_data': List of detrended and centered measurements
        - 'peak_to_peak': Peak-to-peak value of detrended data
        - 'slope': Slope of fitted line
        - 'intercept': Intercept of fitted line
        - 'raw_trend': The linear trend that was removed
    """
    # Convert inputs to numpy arrays
    x_array = np.array(positions)
    y_array = np.array(measurements)
    
    # Fit a line to the data
    coefficients = np.polyfit(x_array, y_array, 1)
    slope = coefficients[0]
    intercept = coefficients[1]
    
    # Calculate the linear trend
    trend = slope * x_array + intercept
    
    # Remove trend
    detrended = y_array - trend
    
    # Center about zero
    mean_value = np.mean(detrended)
    detrended_centered = detrended - mean_value
    
    # Calculate peak-to-peak
    min_val = min(detrended_centered)
    max_val = max(detrended_centered)
    peak_to_peak = max_val - min_val
    
    if plot:
        # Create figure with 2 subplots
        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 8))
        
        # Plot raw data and fitted line
        ax1.plot(x_array, y_array, 'bo-', label='Raw Data')
        ax1.plot(x_array, trend, 'r--', label=f'Fitted Line (slope={slope:.6f})')
        ax1.set_title('Raw Data with Fitted Line')
        ax1.set_xlabel('Position')
        ax1.set_ylabel('Measurement')
        ax1.grid(True)
        ax1.legend()
        
        # Plot detrended data
        ax2.plot(x_array, detrended_centered, 'go-', label='Detrended Data')
        ax2.axhline(y=0, color='r', linestyle='--', label='Zero Line')
        ax2.set_title(f'Detrended Data (Peak-to-Peak: {peak_to_peak:.6f})')
        ax2.set_xlabel('Position')
        ax2.set_ylabel('Detrended Measurement')
        ax2.grid(True)
        ax2.legend()
        
        plt.tight_layout()
        plt.show()
    
    return {
        'detrended_data': list(detrended_centered),
        'peak_to_peak': peak_to_peak,
        'slope': slope,
        'intercept': intercept,
        'raw_trend': list(trend)
    }

if __name__ == "__main__":
    # Example usage
    positions = [0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100, 110, 120, 130, 140, 150, 160, 170, 180, 190, 200]
    measurements = [2.1,2.17,2.28,1.84,1.89,1.9,1.67,1.13,0.55,0.22,0,0.42,0.6,1.17,1.6,1.54,1.65,1.68,1.8,1.85,2]
    
    results = calculate_flatness(positions, measurements)
    print(f"Peak-to-Peak Flatness: {results['peak_to_peak']:.6f}")
    print(f"Slope of fitted line: {results['slope']:.6f}")
    print(f"Intercept of fitted line: {results['intercept']:.6f}") 