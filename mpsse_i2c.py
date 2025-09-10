"""
@file mpsse_i2c.py
@brief This module provides the I2C master implementation using the FTDI MPSSE.
It defines the necessary classes and methods for I2C communication.
"""
import logging
from typing import List, Union
import mpsse_config as config
from mpsse_comm import MpsseComm
import ftd2xx
import math

class MpsseI2c:
    """
    @brief A class to handle I2C communication using the MPSSE.

    This class provides methods to configure the MPSSE for I2C,
    and to perform I2C write and read operations. It abstracts the low-level MPSSE commands
    for I2C start, stop, byte send, and byte read operations, making it easier to interact
    with I2C slave devices.
    """

    def __init__(self, device_description: str, clock_speed_khz: float = 100.0, enable_clock_stretching=False, clock_stretching_before_ack = False, nop_cycles_when_send=1, nop_cycles_when_read=1):
        """
        @brief Initializes the MpsseI2c object.

        @param device_description: A string describing the FTDI device (e.g., "Dual RS232-HS A").
        @param clock_speed_khz: The desired I2C clock speed in kHz (e.g., 100 for Standard Mode, 400 for Fast Mode).
                                 The actual clock speed will be derived from the 60MHz base clock of the FTDI chip.
        @param enable_clock_stretching: Boolean to enable/disable I2C clock stretching.
                                         When enabled, the MPSSE will wait for the slave to release SCL.
                                         Refer to https://eblot.github.io/pyftdi/api/i2c.html#wiring to ensure
                                         wiring is correct, otherwise the MPSSE might deadlock waiting for SCL.
        @param nop_cycles_when_send: Number of NOP cycles to insert during a send operation, for timing adjustments.
        @param nop_cycles_when_read: Number of NOP cycles to insert during a read operation, for timing adjustments.
        """
        self.com                                                = MpsseComm(device_description)
        self.clock_speed_khz                                    = clock_speed_khz
        self.enable_clock_stretching                            = enable_clock_stretching
        self.clock_stretching_before_ack                        = clock_stretching_before_ack
        self.nop_cycles_when_send                               = nop_cycles_when_send
        self.nop_cycles_when_read                               = nop_cycles_when_read
        self._i2c_start_cmd                                     = bytearray()
        self._i2c_stop_cmd                                      = bytearray()
        self._i2c_send_byte_cmd                                 = bytearray()
        self._i2c_read_byte_cmd                                 = bytearray()
        self._data_byte_offset_send                             = 0
        self._ack_byte_offset_read                              = 0

    def __enter__(self):
        """Context manager entry: Opens and initializes the device."""
        self.open()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit: Closes the device."""
        self.close()

    def open(self) -> bool:
        """
        @brief Opens and initializes the FTDI device for I2C communication.

        This method performs the following steps:
        1. Opens the underlying FTDI device.
        2. Initializes the MPSSE (Multi-Protocol Synchronous Serial Engine).
        3. Configures the MPSSE specifically for I2C communication based on the
           `clock_speed_khz` and `enable_clock_stretching` settings.

        @return True if the device was successfully opened and configured, False otherwise.
        """
        try:
            if not self.com.open_device():
                logging.error("Failed to open FTDI device.")
                return False
            if not self.com.init_mpsse():
                logging.error("Failed to initialize MPSSE.")
                return False
            if not self.config_i2c():
                logging.error("Failed to configure I2C.")
                return False
            return True
        except Exception as e:
            logging.error(f"An error occurred during device opening and configuration: {e}", exc_info=True)
            return False

    def close(self):
        """
        @brief Closes the FTDI device.

        This method de-initializes the MPSSE and closes the connection to the FTDI device,
        releasing any resources held by it.
        """
        self.com.close_device()

    def config_i2c(self) -> bool:
        """
        @brief Configures the MPSSE for I2C communication.

        This method sets up the FTDI device's MPSSE engine for I2C operation.
        It involves several key steps:
        1. Calculates and sets the clock divisor for the desired I2C clock speed.
        2. Enables 3-phase data clocking, which is essential for I2C timing.
        3. Disables loopback mode.
        4. Configures the "Drive-Zero" feature for FT232H devices to ensure proper open-drain behavior.
        5. Sets the initial GPIO states for the SDA (Serial Data) and SCL (Serial Clock) lines.
        6. Configures adaptive clocking (clock stretching) based on the `enable_clock_stretching` setting.
        7. Sends all configuration commands to the FTDI device.
        8. Generates the I2C command templates (start, stop, send byte, read byte) for later use.

        @return True if configuration is successful, False otherwise.
        """
        try:
            # Calculate the clock divisor for the desired I2C clock speed.
            # The formula is based on the 60MHz base clock of the FTDI chip for MPSSE.
            clk_div = math.ceil((20000.0 / self.clock_speed_khz) - 1)
            logging.info(f"I2C Clock speed is {self.clock_speed_khz} kHz, clock divider is 0x{clk_div:04X}")

            self.com.ReadAllMPSSEBuffer()

            # Bad command synchronization
            self.com.write(bytes([config.FTx232H_BadCommands.BadCommands_AA]))
            self.com.wait_for_rx_buffer_ready()
            response = self.com.ReadAllMPSSEBuffer()
            if not response or response[0] != 0xFA or response[1] != config.FTx232H_BadCommands.BadCommands_AA:
                logging.error(f"Bad Command Echo fail: 0x{config.FTx232H_BadCommands.BadCommands_AA:02X}")
                return False
            else:
                logging.info(f"Bad Command Echo success 0x{config.FTx232H_BadCommands.BadCommands_AA:02X}")


            self.com.write(bytes([config.FTx232H_BadCommands.BadCommands_AB]))
            self.com.wait_for_rx_buffer_ready()
            response = self.com.ReadAllMPSSEBuffer()
            if not response or response[0] != 0xFA or response[1] != config.FTx232H_BadCommands.BadCommands_AB:
                logging.error(f"Bad Command Echo fail: 0x{config.FTx232H_BadCommands.BadCommands_AB:02X}")
                return False
            else:
                logging.info(f"Bad Command Echo success 0x{config.FTx232H_BadCommands.BadCommands_AB:02X}")

            buffer = bytearray()
            # Disable clock divide by 5 for 60Mhz master clock (default for FT232H/FT2232H)
            buffer.append(config.FTx232H_ClockCommand.DisableClockDividerBy5)
            # Enable 3 phase data clock. This is crucial for I2C to allow data to be valid
            # on both clock edges (SDA changes on falling edge, sampled on rising edge).
            buffer.append(config.FTx232H_ClockCommand.Enable3PhaseClock)
            # Set the clock divisor for the I2C clock frequency.
            buffer.append(config.FTx232H_ClockCommand.SetClockDivisor)
            buffer.append((clk_div >> 0) & 0xFF)  # Low byte of clk_div
            buffer.append((clk_div >> 8) & 0xFF)  # High byte of clk_div
            # Disable loopback mode (used for internal testing, not needed for I2C).
            buffer.append(config.FTx232H_LoopbackCommand.Disable)

            # For FT232H/FT2232H, enable the "Drive-Zero" mode on the ADbus pins.
            # This ensures that the pins are actively driven low when outputting a '0'.
            if self.com.device_type == ftd2xx.defines.DEVICE_232H: # Assuming device_type is set in MpsseCom
                buffer.append(config.FTx232H_DriveZeroCommand.DriveZero)
                buffer.append(0x07) # Set AD0, AD1, AD2 to be driven zero
                buffer.append(0x00) # Reserved
                adbus_val = config.FTx232H_ADBUS_Value.SDAhi_SCLhi       | (config.FTx232H_GPIO_Value.LowData      & 0xF8)
                adbus_dir = config.FTx232H_ADBUS_Direction.SDAout_SCLout | (config.FTx232H_GPIO_Value.LowDirection & 0xF8)
            else:
                adbus_val = config.FTx232H_ADBUS_Value.SDAlo_SCLlo       | (config.FTx232H_GPIO_Value.LowData      & 0xF8)
                adbus_dir = config.FTx232H_ADBUS_Direction.SDAout_SCLout | (config.FTx232H_GPIO_Value.LowDirection & 0xF8)

            buffer.append(config.FTx232H_SetReadDataBitsCommand.SetDataBitsLowByte)
            buffer.append(adbus_val)
            buffer.append(adbus_dir)

            # Configure adaptive clocking (clock stretching).
            # If enabled, the MPSSE will monitor the SCL line and stretch the clock
            # if the slave device pulls SCL low.
            if self.enable_clock_stretching:
                buffer.append(config.FTx232H_ClockCommand.EnableAdaptiveClock)
                logging.info("Clock Stretching enabled, please refer to https://eblot.github.io/pyftdi/api/i2c.html#wiring to make sure wiring is right, otherwise the MPSSE will deadlocks on waiting for SCL being high which never happen")
            else:
                buffer.append(config.FTx232H_ClockCommand.DisableAdaptiveClock)

            # Send the configuration commands to the FTDI device.
            if len(buffer) != self.com.write(bytes(buffer)):
                logging.error("I2C configuration failed")
                return False

            nop_count = math.ceil(120.27 * math.pow(math.e, -0.000002 * self.clock_speed_khz * 1000))
            if self.nop_cycles_when_send <= 0:
                self.nop_cycles_when_send = nop_count
            if self.nop_cycles_when_read <= 0:
                self.nop_cycles_when_read = nop_count
            logging.info(f"nop_cycles_when_send: {self.nop_cycles_when_send}, nop_cycles_when_read: {self.nop_cycles_when_read}")

            # Generate the I2C command templates (start, stop, send byte, read byte).
            self._generate_i2c_commands()
            return True
        except Exception as e:
            logging.error(f"An error occurred during I2C configuration: {e}", exc_info=True)
            return False

    def _generate_i2c_commands(self):
        """
        @brief Generates the I2C command templates (start, stop, send byte, read byte).

        These templates are pre-calculated to optimize performance during I2C transactions.
        They are stored as bytearrays within the class instance.
        """
        self._generate_i2c_start_command()
        self._generate_i2c_stop_command()
        self._generate_i2c_send_byte_command()
        self._generate_i2c_read_byte_command()

    def _generate_i2c_start_command(self):
        """
        @brief Generates the MPSSE command sequence for an I2C START condition.

        A START condition is defined by a high-to-low transition on the SDA line
        while SCL is high. This sequence ensures the correct timing and signal
        levels for initiating an I2C communication.
        The commands are repeated `I2C_MIN_SETUP_CYCLES` times to ensure the minimum
        period of the start setup time, as recommended by FTDI application notes.
        """
        buffer = bytearray()

        # Define initial ADBUS values and directions for I2C.
        # AD0 (SCL) and AD1 (SDA) are configured as outputs.
        # The 0xF8 mask ensures that only the lower 3 bits (AD0, AD1, AD2) are affected,
        # preserving the state of other GPIOs if they were used.
        adbus_val = config.FTx232H_ADBUS_Value.SDAhi_SCLhi       | (config.FTx232H_GPIO_Value.LowData      & 0xF8)
        adbus_dir = config.FTx232H_ADBUS_Direction.SDAout_SCLout | (config.FTx232H_GPIO_Value.LowDirection & 0xF8)

        # Stage 1: Both SCL and SDA high (idle state)
        # This step ensures that the bus is in a defined idle state before the START condition.
        # Repeating the command multiple times helps meet the minimum setup time for the START condition.
        for _ in range(config.I2C_MIN_SETUP_CYCLES):
            buffer.append(config.FTx232H_SetReadDataBitsCommand.SetDataBitsLowByte) # Command to set ADBUS states
            buffer.append(adbus_val) # Value to set on ADBUS pins
            buffer.append(adbus_dir) # Direction to set for ADBUS pins (all outputs for this stage)

        # Stage 2: SDA low, SCL high
        # This is the actual high-to-low transition on SDA while SCL is high, forming the START condition.
        # SDA (AD1) goes from high to low. SCL (AD0) remains high.
        adbus_val = config.FTx232H_ADBUS_Value.SDAlo_SCLhi       | (config.FTx232H_GPIO_Value.LowData      & 0xF8)
        for _ in range(config.I2C_MIN_SETUP_CYCLES):
            buffer.append(config.FTx232H_SetReadDataBitsCommand.SetDataBitsLowByte)
            buffer.append(adbus_val)
            buffer.append(adbus_dir)

        # Stage 3: Both SCL and SDA low
        # After the START condition, both lines are pulled low to prepare for data transfer.
        # SCL (AD0) goes from high to low. SDA (AD1) remains low.
        adbus_val = config.FTx232H_ADBUS_Value.SDAlo_SCLlo       | (config.FTx232H_GPIO_Value.LowData      & 0xF8)
        for _ in range(config.I2C_MIN_SETUP_CYCLES):
            buffer.append(config.FTx232H_SetReadDataBitsCommand.SetDataBitsLowByte)
            buffer.append(adbus_val)
            buffer.append(adbus_dir)

        self._i2c_start_cmd = bytes(buffer)

    def _generate_i2c_stop_command(self):
        """
        @brief Generates the MPSSE command sequence for an I2C STOP condition.

        A STOP condition is defined by a low-to-high transition on the SDA line
        while SCL is high. This sequence ensures the correct timing and signal
        levels for terminating an I2C communication.
        The commands are repeated `I2C_MIN_SETUP_CYCLES` times to ensure the minimum
        period of the stop setup time, as recommended by FTDI application notes.
        """
        buffer = bytearray()

        # Define initial ADBUS values and directions for I2C.
        # AD0 (SCL) and AD1 (SDA) are configured as outputs.
        # The 0xF8 mask ensures that only the lower 3 bits (AD0, AD1, AD2) are affected,
        # preserving the state of other GPIOs if they were used.
        adbus_val = config.FTx232H_ADBUS_Value.SDAhi_SCLlo       | (config.FTx232H_GPIO_Value.LowData      & 0xF8)
        adbus_dir = config.FTx232H_ADBUS_Direction.SDAout_SCLout | (config.FTx232H_GPIO_Value.LowDirection & 0xF8)

        # Stage 1: SDA high, SCL low
        # This state is typically entered after the last data bit has been clocked out.
        for _ in range(config.I2C_MIN_SETUP_CYCLES):
            buffer.append(config.FTx232H_SetReadDataBitsCommand.SetDataBitsLowByte) # Command to set ADBUS states
            buffer.append(adbus_val) # Value to set on ADBUS pins
            buffer.append(adbus_dir) # Direction to set for ADBUS pins (all outputs for this stage)

        # Stage 2: Both SCL and SDA low
        # SCL goes low, while SDA remains high. This is part of the transition to the STOP condition.
        adbus_val = config.FTx232H_ADBUS_Value.SDAlo_SCLlo       | (config.FTx232H_GPIO_Value.LowData      & 0xF8)
        for _ in range(config.I2C_MIN_SETUP_CYCLES):
            buffer.append(config.FTx232H_SetReadDataBitsCommand.SetDataBitsLowByte)
            buffer.append(adbus_val)
            buffer.append(adbus_dir)

        # Stage 3: SDA low, SCL high
        # SCL goes high while SDA is still low. This prepares for the final SDA transition.
        adbus_val = config.FTx232H_ADBUS_Value.SDAlo_SCLhi       | (config.FTx232H_GPIO_Value.LowData      & 0xF8)
        for _ in range(config.I2C_MIN_SETUP_CYCLES):
            buffer.append(config.FTx232H_SetReadDataBitsCommand.SetDataBitsLowByte)
            buffer.append(adbus_val)
            buffer.append(adbus_dir)

        # Stage 4: Both SCL and SDA high (idle state)
        # SDA goes high while SCL is high, completing the STOP condition and returning the bus to idle.
        adbus_val = config.FTx232H_ADBUS_Value.SDAhi_SCLhi       | (config.FTx232H_GPIO_Value.LowData      & 0xF8)
        for _ in range(config.I2C_MIN_SETUP_CYCLES):
            buffer.append(config.FTx232H_SetReadDataBitsCommand.SetDataBitsLowByte)
            buffer.append(adbus_val)
            buffer.append(adbus_dir)

        self._i2c_stop_cmd = bytes(buffer)

    def _generate_i2c_send_byte_command(self):
        """
        @brief Generates the MPSSE command sequence to send a single byte over I2C.

        This sequence includes clocking out 8 data bits (MSB first) and then
        reading the ACK/NACK bit from the slave device. It also handles the
        transition of the SDA line from output to input for reading the ACK/NACK.
        The logic differs slightly between FT232H (which supports open-drain) and
        other FTDI devices (like FT2232H/FT4232H).
        """
        buffer = bytearray()

        if self.com.device_type == ftd2xx.defines.DEVICE_232H:
            # FT232H specific sequence (supports open-drain)

            # Command to clock out 1 byte, MSB first, on the falling edge of SCL.
            # The actual data byte will be inserted at `_data_byte_offset_send` later.
            buffer.append(config.FTx232H_DataShiftingCommand.MSB_Falling_Edge_Clock_Byte_Out)
            buffer.append(0x00) # Length L (0x0000 means 1 byte)
            buffer.append(0x00) # Length H
            buffer.append(0x00) # Data byte placeholder (will be replaced with actual data)
            self._data_byte_offset_send = len(buffer) - 1 # Store offset for data byte

            # Put line back to idle (data released, clock pulled low)
            # This sets SDA high (released) and SCL low, preparing for the ACK/NACK bit.
            adbus_val = config.FTx232H_ADBUS_Value.SDAhi_SCLlo       | (config.FTx232H_GPIO_Value.LowData      & 0xF8)
            adbus_dir = config.FTx232H_ADBUS_Direction.SDAout_SCLout | (config.FTx232H_GPIO_Value.LowDirection & 0xF8)
            # Insert NOP cycles for timing, especially if clock stretching is not before ACK.
            for _ in range(self.nop_cycles_when_send):
                buffer.append(config.FTx232H_SetReadDataBitsCommand.SetDataBitsLowByte)
                buffer.append(adbus_val) # Value to set on ADBUS pins
                buffer.append(adbus_dir) # Direction to set for ADBUS pins
                if not self.clock_stretching_before_ack:
                    # If clock stretching is not before ACK, we only need one NOP cycle here.
                    break

            # Command to clock in 1 bit (the ACK/NACK bit), MSB first, on the rising edge of SCL.
            buffer.append(config.FTx232H_DataShiftingCommand.MSB_Rising_Edge_Clock_Bit_In)
            buffer.append(0x00) # Length (0x00 means 1 bit)

            # Keep the pin status and wait for a while (more NOP cycles).
            # This ensures the ACK/NACK bit is properly sampled.
            for _ in range(self.nop_cycles_when_send):
                buffer.append(config.FTx232H_SetReadDataBitsCommand.SetDataBitsLowByte)
                buffer.append(adbus_val)
                buffer.append(adbus_dir)
                if self.clock_stretching_before_ack:
                    # If clock stretching is before ACK, we only need one NOP cycle here.
                    break
        else:
            # FT2232H/FT4232H specific sequence (no open-drain support, requires explicit direction changes)

            # Set directions of clock and data to output in preparation for clocking out a byte.
            # Both SDA and SCL are driven low initially.
            adbus_val = config.FTx232H_ADBUS_Value.SDAlo_SCLlo       | (config.FTx232H_GPIO_Value.LowData      & 0xF8)
            adbus_dir = config.FTx232H_ADBUS_Direction.SDAout_SCLout | (config.FTx232H_GPIO_Value.LowDirection & 0xF8)
            buffer.append(config.FTx232H_SetReadDataBitsCommand.SetDataBitsLowByte)
            buffer.append(adbus_val)
            buffer.append(adbus_dir)

            # Command to clock out 1 byte, MSB first, on the falling edge of SCL.
            buffer.append(config.FTx232H_DataShiftingCommand.MSB_Falling_Edge_Clock_Byte_Out)
            buffer.append(0x00) # Length L
            buffer.append(0x00) # Length H
            buffer.append(0x00) # Data byte placeholder
            self._data_byte_offset_send = len(buffer) - 1

            # Put line back to idle (data released, clock pulled low) so that the target can drive data line.
            # SDA is set as input (released), SCL remains output (low).
            adbus_dir = config.FTx232H_ADBUS_Direction.SDAin_SCLout | (config.FTx232H_GPIO_Value.LowDirection & 0xF8)
            for _ in range(self.nop_cycles_when_send):
                buffer.append(config.FTx232H_SetReadDataBitsCommand.SetDataBitsLowByte)
                buffer.append(adbus_val)
                buffer.append(adbus_dir)
                if not self.clock_stretching_before_ack:
                    break

            # Command to clock in 1 bit (the ACK/NACK bit), MSB first, on the rising edge of SCL.
            buffer.append(config.FTx232H_DataShiftingCommand.MSB_Rising_Edge_Clock_Bit_In)
            buffer.append(0x00) # Length (0x00 means 1 bit)

            # Put line back to idle (data released, clock pulled low).
            # Both SDA and SCL are driven high initially.
            adbus_val = config.FTx232H_ADBUS_Value.SDAhi_SCLlo       | (config.FTx232H_GPIO_Value.LowData      & 0xF8)
            adbus_dir = config.FTx232H_ADBUS_Direction.SDAout_SCLout | (config.FTx232H_GPIO_Value.LowDirection & 0xF8)
            for _ in range(self.nop_cycles_when_send):
                buffer.append(config.FTx232H_SetReadDataBitsCommand.SetDataBitsLowByte)
                buffer.append(adbus_val)
                buffer.append(adbus_dir)
                if self.clock_stretching_before_ack:
                    break

        self._i2c_send_byte_cmd = bytes(buffer)

    def _generate_i2c_read_byte_command(self):
        """
        @brief Generates the MPSSE command sequence to read a single byte over I2C.

        This sequence includes clocking in 8 data bits (MSB first) and then
        sending an ACK/NACK bit to the slave device. It also handles the
        transition of the SDA line from input to output for sending the ACK/NACK.
        The logic differs slightly between FT232H (which supports open-drain) and
        other FTDI devices (like FT2232H/FT4232H).
        """
        buffer = bytearray()

        if self.com.device_type == ftd2xx.defines.DEVICE_232H:
            # FT232H specific sequence (supports open-drain)

            # Command to clock in 1 byte, MSB first, on the rising edge of SCL.
            buffer.append(config.FTx232H_DataShiftingCommand.MSB_Rising_Edge_Clock_Byte_In)
            buffer.append(0x00) # Length L (0x0000 means 1 byte)
            buffer.append(0x00) # Length H

            # Command to clock out 1 bit (the ACK/NACK bit), MSB first, on the falling edge of SCL.
            # The actual ACK/NACK bit will be inserted at `_ack_byte_offset_read` later.
            buffer.append(config.FTx232H_DataShiftingCommand.MSB_Falling_Edge_Clock_Bit_Out)
            buffer.append(0x00) # Length (0x00 means 1 bit)
            buffer.append(0x00) # ACK/NACK bit placeholder (will be replaced with actual ACK/NACK)
            self._ack_byte_offset_read = len(buffer) - 1 # Store offset for ACK/NACK bit

            # Put line back to idle (data released, clock pulled low).
            # This sets SDA high (released) and SCL low.
            adbus_val = config.FTx232H_ADBUS_Value.SDAhi_SCLlo       | (config.FTx232H_GPIO_Value.LowData      & 0xF8)
            adbus_dir = config.FTx232H_ADBUS_Direction.SDAout_SCLout | (config.FTx232H_GPIO_Value.LowDirection & 0xF8)
            # Insert NOP cycles for timing.
            for _ in range(self.nop_cycles_when_read):
                buffer.append(config.FTx232H_SetReadDataBitsCommand.SetDataBitsLowByte)
                buffer.append(adbus_val)
                buffer.append(adbus_dir)
                if self.clock_stretching_before_ack:
                    # It has been verified that even if Clock Stretching occurs before ACK,
                    # this cycle is necessary, otherwise wrong data will be read.
                    pass
        else:
            # FT2232H/FT4232H specific sequence (no open-drain support, requires explicit direction changes)

            # Ensure SDA line is definitely an input to receive data from the slave.
            # SCL remains output (low).
            adbus_val = config.FTx232H_ADBUS_Value.SDAlo_SCLlo      | (config.FTx232H_GPIO_Value.LowData & 0xF8)
            adbus_dir = config.FTx232H_ADBUS_Direction.SDAin_SCLout | (config.FTx232H_GPIO_Value.LowDirection & 0xF8)
            buffer.append(config.FTx232H_SetReadDataBitsCommand.SetDataBitsLowByte)
            buffer.append(adbus_val)
            buffer.append(adbus_dir)

            # Command to clock in 1 byte, MSB first, on the rising edge of SCL.
            buffer.append(config.FTx232H_DataShiftingCommand.MSB_Rising_Edge_Clock_Byte_In)
            buffer.append(0x00) # Length L
            buffer.append(0x00) # Length H

            # Change direction back to output and clock out one ACK/NACK bit.
            # SDA is driven high (released), SCL is driven low.
            adbus_val = config.FTx232H_ADBUS_Value.SDAhi_SCLlo       | (config.FTx232H_GPIO_Value.LowData      & 0xF8)
            adbus_dir = config.FTx232H_ADBUS_Direction.SDAout_SCLout | (config.FTx232H_GPIO_Value.LowDirection & 0xF8)
            # Insert NOP cycles for timing.
            for _ in range(self.nop_cycles_when_read):
                buffer.append(config.FTx232H_SetReadDataBitsCommand.SetDataBitsLowByte)
                buffer.append(adbus_val)
                buffer.append(adbus_dir)
                # It has been verified that no matter Clock Stretching is before or after ACK,
                # it can only be set once.
                if True or self.clock_stretching_before_ack:
                    break

            # Clock out ACK/NACK bit
            buffer.append(config.FTx232H_DataShiftingCommand.MSB_Falling_Edge_Clock_Bit_Out)
            buffer.append(0x00)
            buffer.append(0x00) # ACK/NACK bit placeholder
            self._ack_byte_offset_read = len(buffer) - 1

            # Insert NOP cycles for timing.
            for _ in range(self.nop_cycles_when_read):
                buffer.append(config.FTx232H_SetReadDataBitsCommand.SetDataBitsLowByte)
                buffer.append(adbus_val)
                buffer.append(adbus_dir)
                if self.clock_stretching_before_ack:
                    # It has been verified that even if Clock Stretching occurs before ACK,
                    # this cycle is necessary, otherwise wrong data will be read.
                    pass

        self._i2c_read_byte_cmd = bytes(buffer)

    def write(self, slave_address: int, mem_addr: List[int], data: List[int]) -> bool:
        """
        @brief Writes data to an I2C slave device.

        This function is the same as http://www.xdimax.com/sub20/doc/HTML/sub_i2c_write.htm

        This function performs a complete I2C write transaction, including:
        1. Sending a START condition.
        2. Sending the slave address with the write bit (LSB = 0).
        3. Optionally sending memory address bytes (for devices like EEPROMs).
        4. Sending the data bytes to be written.
        5. Sending a STOP condition.
        Finally checks for ACK/NACK responses after all byte sent.

        @param slave_address: The 8-bit I2C slave address.
        @param data: A list of integer data bytes to write to the slave.
        @param mem_addr: Optional. A list of integer memory address bytes to send before the data.
                         Used for devices like EEPROMs that require an internal address.

        @return True if the write operation was successful (all ACKs received), False otherwise.
        """
        try:
            if not isinstance(data, list):
                data = [data]

            full_command = bytearray()
            num_acks_expected = 0

            # If memory address is provided, first send the slave address with write bit
            # and then the memory address(es).
            if mem_addr is not None:
                # Start condition
                full_command.extend(self._i2c_start_cmd)

                # Send slave address with write bit (LSB = 0)
                send_cmd = bytearray(self._i2c_send_byte_cmd)
                send_cmd[self._data_byte_offset_send] = slave_address & 0xFE # Clear LSB for write operation
                full_command.extend(send_cmd)
                num_acks_expected += 1

                # Ensure mem_addr is a list, even if a single integer was passed.
                if not isinstance(mem_addr, list):
                    mem_addr = [mem_addr]
                # Send memory address bytes
                for addr_byte in mem_addr:
                    send_cmd = bytearray(self._i2c_send_byte_cmd)
                    send_cmd[self._data_byte_offset_send] = addr_byte
                    full_command.extend(send_cmd)
                    num_acks_expected += 1

            # (Repeated) Start condition: Always send a start condition before sending the slave address
            # for the actual data transfer, even if no memory address was sent.
            full_command.extend(self._i2c_start_cmd)

            # Send slave address with write bit (LSB is 0 for write)
            send_cmd = bytearray(self._i2c_send_byte_cmd)
            send_cmd[self._data_byte_offset_send] = slave_address & 0xFE # Clear LSB for write operation
            full_command.extend(send_cmd)
            num_acks_expected += 1

            # Send data bytes
            for byte_to_send in data:
                send_cmd = bytearray(self._i2c_send_byte_cmd)
                send_cmd[self._data_byte_offset_send] = byte_to_send
                full_command.extend(send_cmd)
                num_acks_expected += 1

            # Stop condition
            full_command.extend(self._i2c_stop_cmd)
            # Send immediate command to ensure all buffered commands are sent to the FTDI device.
            full_command.append(config.FTx232H_Instructions.SendImmediate)

            # Send the command buffer to the FTDI device.
            # The length of the sent command must match the expected length.
            if len(full_command) != self.com.write(bytes(full_command)):
                logging.error("I2C Write failed: Mismatch in bytes written.")
                return False

            # Wait for the receive buffer to be ready with the ACK/NACK responses.
            self.com.wait_for_rx_buffer_ready()
            # Read the ACK/NACK responses from the device.
            ack_data = self.com.ReadAllMPSSEBuffer()

            # Check if the number of received ACK/NACK bytes matches the expected count.
            if len(ack_data) < num_acks_expected:
                logging.error(f"I2C Write failed: Expected {num_acks_expected} ACK/NACK bytes, received {len(ack_data)}.")
                return False

            # Check each ACK/NACK bit. A '0' indicates ACK (acknowledgment), '1' indicates NACK (no acknowledgment).
            for i in range(num_acks_expected):
                # The ACK/NACK bit is the LSB (Least Significant Bit) of the received byte.
                if (ack_data[i] & 0x01) != 0:
                    logging.error(f"NACK detected at byte {i} (0-indexed) during I2C write. "
                                  f"Received: 0x{ack_data[i]:02X}, Expected LSB: 0 (ACK).")
                    return False
            return True
        except Exception as e:
            logging.error(f"An error occurred during I2C write: {e}", exc_info=True)
            return False

    def read(self, slave_address: int, mem_addr: List[int], num_bytes: int) -> Union[List[int], None]:
        """
        @brief Reads data from an I2C slave device.

        This function is the same as http://www.xdimax.com/sub20/doc/HTML/sub_i2c_read.htm

        This function performs a complete I2C read transaction, which can include:
        1. Sending a START condition.
        2. Optionally sending the slave address with the write bit and memory address bytes
           (for random read operations, followed by a repeated START).
        3. Sending the slave address with the read bit (LSB = 1).
        4. Reading the specified number of data bytes from the slave.
        5. Sending ACK after each byte (except the last) and NACK for the last byte.
        6. Sending a STOP condition.

        @param slave_address: The 8-bit I2C slave address.
        @param num_bytes: The number of bytes to read from the slave.
        @param mem_addr: Optional. A list of integer memory address bytes to send before reading.
                         Used for devices like EEPROMs that require an internal address (e.g., SFF-8431).

        @return A list of integer data bytes read from the device, or None if the read operation failed.
        """
        try:
            full_command = bytearray()
            num_acks_expected = 0

            # If memory address is provided
            if mem_addr is not None:
                #Start
                full_command.extend(self._i2c_start_cmd)
                #Send slave address (write)
                send_cmd = bytearray(self._i2c_send_byte_cmd)
                send_cmd[self._data_byte_offset_send] = slave_address & 0xFE # Write bit (0)
                full_command.extend(send_cmd)
                num_acks_expected += 1

                #Send memory address
                if not isinstance(mem_addr, list):
                    mem_addr = [mem_addr]
                for addr_byte in mem_addr:
                    send_cmd = bytearray(self._i2c_send_byte_cmd)
                    send_cmd[self._data_byte_offset_send] = addr_byte
                    full_command.extend(send_cmd)
                    num_acks_expected += 1

            # After sending memory address, a repeated START condition is typically used
            # before sending the slave address with the read bit.
            full_command.extend(self._i2c_start_cmd) # Repeated start

            # Send slave address with read bit (LSB is 1 for read)
            send_cmd = bytearray(self._i2c_send_byte_cmd)
            send_cmd[self._data_byte_offset_send] = slave_address | 0x01 # Read bit (1)
            full_command.extend(send_cmd)
            num_acks_expected += 1

            # Read data bytes and send ACK/NACK
            for i in range(num_bytes):
                read_cmd = bytearray(self._i2c_read_byte_cmd)
                if i == (num_bytes - 1):
                    # For the last byte, send NACK (0xFF) to signal end of read.
                    read_cmd[self._ack_byte_offset_read] = 0xFF  # NACK
                else:
                    # For all other bytes, send ACK (0x00).
                    read_cmd[self._ack_byte_offset_read] = 0x00  # ACK
                full_command.extend(read_cmd)

            # Stop condition
            full_command.extend(self._i2c_stop_cmd)
            # Send immediate command to ensure all buffered commands are sent.
            full_command.append(config.FTx232H_Instructions.SendImmediate)

            # Flush any pending data in the receive buffer before sending commands.
            self.com.ReadAllMPSSEBuffer()
            # Send the command buffer to the FTDI device.
            if len(full_command) != self.com.write(bytes(full_command)):
                logging.error("I2C Read fail")
                return None

            # Wait for the receive buffer to be ready with the expected number of bytes.
            # This is crucial for synchronous read operations.
            self.com.wait_for_rx_buffer_ready()

            # Read the entire response from the device, including ACK/NACKs and data bytes.
            response = self.com.ReadAllMPSSEBuffer()

            if len(response) < (num_acks_expected + num_bytes):
                logging.error("I2C Read No expect ACK/NACK and data get")
                return None

            # Check ACK/NACK responses for the address phase.
            # The first `num_acks_expected` bytes in the response are the ACK/NACKs for the address/command phase.
            for i in range(num_acks_expected):
                if (response[i] & 0x01) != 0:
                    logging.error(f"NACK detected at ACK/NACK byte {i} (0-indexed) during I2C read. "
                                  f"Received: 0x{response[i]:02X}, Expected LSB: 0 (ACK).")
                    return None

            # Return only the data bytes, which start after the ACK/NACK bytes.
            return response[num_acks_expected:]
        except Exception as e:
            logging.error(f"An error occurred during I2C read: {e}", exc_info=True)
            return None

    def sff_8431_read(self, slave_address: int, register_address: int, num_bytes: int) -> Union[List[int], None]:
        """
        @brief Reads data from an SFF-8431 compliant device.
        Reads data from an I2C slave device. Standard SFF-8431 Sequential Address Read(Random), read back specified length data from specified I2C device address and register address. Refer to https://www.10gtek.com/templates/wzten/pdf/SFF-8431-(SFP+%20MSA).pdf#page=62 | Figure 30 Sequential Address Read Starting with Random Read
        """
        return self.read(slave_address, [register_address], num_bytes)

    def sff_8431_write(self, slave_address: int, register_address: int, data: List[int]) -> bool:
        """
        @brief Writes data to an SFF-8431 compliant device.
        Writes data to an I2C slave device. Standard SFF-8431 Sequential Write, write specified length data to specified I2C device address and register address. Refer to https://www.10gtek.com/templates/wzten/pdf/SFF-8431-(SFP+%20MSA).pdf#page=63 | Figure 32 Sequential Write Operation
        """
        if not isinstance(data, list):
            data = [data]
        # Create a new list with the register address followed by the data
        write_data = [register_address] + data
        return self.write(slave_address, None, write_data)
