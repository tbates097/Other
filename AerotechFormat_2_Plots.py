# -*- coding: utf-8 -*-
"""
Created on Thu May 26 15:08:17 2022

@author: shunn
"""
import matplotlib.pyplot as plt
import matplotlib.image as image
import os

class AerotechFormat():
    @staticmethod
    def makeTemplate():
        plt.rcParams.update({'font.size': 6})
        fig = plt.figure()
        fig.set_size_inches(11, 8.5)  # Full page size

        # Aerotech Logo Header
        current_dir = os.getcwd()
        logo_path = os.path.join(current_dir, 'AERO_LogoNoTagline-RGB.png')
        logo = image.imread(logo_path, format='png')
        ax0 = plt.subplot2grid((12, 3), (0, 0), rowspan=1, colspan=3)
        ax0.imshow(logo)
        ax0.axis('off')

        # Top Plot (Plot for Axis 1)
        ax1 = plt.subplot2grid((12, 3), (2, 0), rowspan=3, colspan=3)
        ax1.spines['top'].set_visible(True)
        ax1.spines['right'].set_visible(True)

        # Bottom Plot (Plot for Axis 2)
        ax2 = plt.subplot2grid((12, 3), (6, 0), rowspan=3, colspan=3)
        ax2.spines['top'].set_visible(True)
        ax2.spines['right'].set_visible(True)

        # Text Boxes
        ax3 = plt.subplot2grid((12, 3), (10, 0), rowspan=2, colspan=1)
        ax4 = plt.subplot2grid((12, 3), (10, 1), rowspan=2, colspan=1)
        ax5 = plt.subplot2grid((12, 3), (10, 2), rowspan=2, colspan=1)

        # Customize positions for text boxes
        ax3.set_position([0.1, 0.05, 0.25, 0.15])  # Left text box
        ax4.set_position([0.375, 0.05, 0.25, 0.15])  # Center text box
        ax5.set_position([0.65, 0.05, 0.25, 0.15])  # Right text box

        # Customize each text box
        ax3.text(0.01, 0.9, 'Results', color='black', weight='bold', size=9)
        ax3.text(0.02, 0.20, 'Aerotech Inc.,', color='red', weight='bold', size=7)
        ax3.text(0.02, 0.05, 'Proprietary and Confidential', color='red', weight='bold', size=7)
        ax3.axes.get_xaxis().set_ticks([])
        ax3.axes.get_yaxis().set_ticks([])
      
        ax4.text(0.01, 0.90, 'System Information', color='black', weight='bold', size=9)
        ax4.axes.get_xaxis().set_ticks([])
        ax4.axes.get_yaxis().set_ticks([])
    
        ax5.text(0.01, 0.9, 'Test Conditions', color='black', weight='bold', size=9)
        ax5.axes.get_xaxis().set_ticks([])
        ax5.axes.get_yaxis().set_ticks([])

        return fig, ax1, ax2, ax3, ax4, ax5


if __name__ == '__main__':
    AerotechFormat.makeTemplate()
    
    