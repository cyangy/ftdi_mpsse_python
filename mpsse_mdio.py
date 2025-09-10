"""
@file mpsse_mdio.py
@brief This module provides the MDIO (Management Data Input/Output) interface implementation using the FTDI MPSSE.
It defines the necessary classes and methods for MDIO communication, compliant with IEEE 802.3 standards.
"""
import logging
import math
import ftd2xx
import mpsse_config as config
from mpsse_comm import MpsseComm

class MpsseMdio:
    """
    @brief A class to handle MDIO communication using the MPSSE.

    This class provides methods to configure the MPSSE for MDIO,
    and to perform MDIO write and read operations, adhering to IEEE 802.3 standards.
    """

    def __init__(self, device_description: str, clock_speed_khz: float = 100.0):
        """
        @brief Initializes the MpsseMdio object.

        @param device_description: A string describing the FTDI device (e.g., "Dual RS232-HS A").
        @param clock_speed_khz:    The desired MDIO clock speed in kHz.
                                   The actual clock speed will be derived from the 60MHz base clock of the FTDI chip.
        """
        self.com = MpsseComm(device_description)
        self.clock_speed_khz = clock_speed_khz

    def __enter__(self):
        """Context manager entry."""
        self.open()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.close()

    def open(self) -> bool:
        """
        @brief Opens and initializes the FTDI device for MDIO communication.

        This method performs the following steps:
        1. Opens the underlying FTDI device.
        2. Initializes the MPSSE (Multi-Protocol Synchronous Serial Engine).
        3. Configures the MPSSE specifically for MDIO communication based on the
           `clock_speed_khz` setting.

        @return True if the device was successfully opened and configured, False otherwise.
        """
        try:
            if not self.com.open_device():
                logging.error("Failed to open FTDI device.")
                return False
            if not self.com.init_mpsse():
                logging.error("Failed to initialize MPSSE.")
                return False
            if not self.config_mdio():
                logging.error("Failed to configure MDIO.")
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

    def config_mdio(self) -> bool:
        """
        @brief Configures the MPSSE for MDIO communication.

        This method sets up the FTDI device's MPSSE engine for MDIO operation.
        It involves several key steps:
        1. Calculates and sets the clock divisor for the desired MDIO clock speed.
        2. Disables the internal /5 clock divider for a 60MHz master clock.
        3. Enables 3-phase data clocking, which is often used for synchronous protocols.
        4. Disables loopback mode.
        5. Sets the initial GPIO states for the MDC (Management Data Clock) and MDIO (Management Data Input/Output) lines.
        6. Disables adaptive clocking.

        @return True if configuration is successful, False otherwise.
        """
        try:
            # Flush buffer before sending commands
            self.com.ReadAllMPSSEBuffer()

            # Bad commands check (0xAA)
            self.com.write(bytes([config.FTx232H_BadCommands.BadCommands_AA]))
            self.com.wait_for_rx_buffer_ready()
            response_aa = self.com.ReadAllMPSSEBuffer()
            if len(response_aa) != 2 or response_aa[0] != 0xFA or response_aa[1] != config.FTx232H_BadCommands.BadCommands_AA:
                logging.error(f"Bad Command Echo fail :0x{config.FTx232H_BadCommands.BadCommands_AA:02X}")
                return False
            else:
                logging.info(f"Bad Command Echo successful 0x{config.FTx232H_BadCommands.BadCommands_AA:02X}")

            # Bad commands check (0xAB)
            self.com.write(bytes([config.FTx232H_BadCommands.BadCommands_AB]))
            self.com.wait_for_rx_buffer_ready()
            response_ab = self.com.ReadAllMPSSEBuffer()
            if len(response_ab) != 2 or response_ab[0] != 0xFA or response_ab[1] != config.FTx232H_BadCommands.BadCommands_AB:
                logging.error(f"Bad Command Echo fail :0x{config.FTx232H_BadCommands.BadCommands_AB:02X}")
                return False
            else:
                logging.info(f"Bad Command Echo successful 0x{config.FTx232H_BadCommands.BadCommands_AB:02X}")

            # Calculate the clock divisor for the desired clock speed.
            # The formula is based on the 60MHz base clock of the FTDI chip.
            clk_div = math.ceil((20000.0 / self.clock_speed_khz) - 1)
            logging.info(f"Target Clock speed is {self.clock_speed_khz} kHz, clock divider is 0x{clk_div:04X}")

            buffer = bytearray()
            # Disable clock divide by 5 for 60Mhz master clock (default for FT232H/FT2232H)
            buffer.append(config.FTx232H_ClockCommand.DisableClockDividerBy5)
            # Enable 3 phase data clock. This is crucial for I2C to allow data to be valid
            # on both clock edges (SDA changes on falling edge, sampled on rising edge).
            buffer.append(config.FTx232H_ClockCommand.Enable3PhaseClock)
            # Set the clock divisor for the MDIO clock frequency.
            buffer.append(config.FTx232H_ClockCommand.SetClockDivisor)
            buffer.append( clk_div       & 0xFF) # Low byte of clk_div
            buffer.append((clk_div >> 8) & 0xFF) # High byte of clk_div
            # Disable loopback mode (used for internal testing, not needed for MDIO).
            buffer.append(config.FTx232H_LoopbackCommand.Disable)

            # Set initial GPIO states for MDIO (MDC/MDIO lines).
            # For MDIO, AD0 is MDC (clock) and AD1 is MDIO (data).
            # Initially, both MDC and MDIO are high (idle state).
            adbus_val = 0
            adbus_dir = 0
            if self.com.device_type == ftd2xx.defines.DEVICE_232H:
                buffer.append(config.FTx232H_DriveZeroCommand.DriveZero)
                buffer.append(0x07) # Set AD0, AD1, AD2 to be driven zero
                buffer.append(0x00) # Reserved
                adbus_val = config.FTx232H_ADBUS_Value.SDAhi_SCLhi       | config.FTx232H_GPIO_Value.LowData
                adbus_dir = config.FTx232H_ADBUS_Direction.SDAout_SCLout | config.FTx232H_GPIO_Value.LowDirection
            else:
                adbus_val = config.FTx232H_ADBUS_Value.SDAlo_SCLlo       | config.FTx232H_GPIO_Value.LowData
                adbus_dir = config.FTx232H_ADBUS_Direction.SDAout_SCLout | config.FTx232H_GPIO_Value.LowDirection

            buffer.append(config.FTx232H_SetReadDataBitsCommand.SetDataBitsLowByte)
            buffer.append(adbus_val)
            buffer.append(adbus_dir)

            # Disable adaptive clocking (always disabled for MDIO in C code).
            buffer.append(config.FTx232H_ClockCommand.DisableAdaptiveClock)

            # Send the configuration commands to the FTDI device.
            if len(buffer) == self.com.write(bytes(buffer)):
                logging.info("MDIO configuration successful.")
            else:
                logging.error("MDIO configuration failed.")
                return False
            return True
        except Exception as e:
            logging.error(f"An error occurred during MDIO configuration: {e}", exc_info=True)
            return False

    def _generate_mdio_setup_command(self, mdio_clause, op_code, phy_addr, reg_addr, data_to_send=0):
        """Generates the MPSSE command sequence for a single MDIO frame.

        Args:
            mdio_clause: The MDIO clause (22 or 45).
            op_code: The MDIO operation code.
            phy_addr: The 5-bit physical address (Clause 22) or port address (Clause 45).
            reg_addr: The 5-bit register address (Clause 22) or device address (Clause 45).
            data_to_send: The 16-bit data for Write operations, or the 16-bit register address for Clause 45 Address operations.

        Returns:
            A bytearray containing the MPSSE command sequence.
        """
        buffer = bytearray()

        # Configure MDC/MDIO pins for the operation
        adbus_val = config.FTx232H_ADBUS_Value.SDAlo_SCLlo       | config.FTx232H_GPIO_Value.LowData
        adbus_dir = config.FTx232H_ADBUS_Direction.SDAout_SCLout | config.FTx232H_GPIO_Value.LowDirection
        buffer.append(config.FTx232H_SetReadDataBitsCommand.SetDataBitsLowByte)
        buffer.append(adbus_val)
        buffer.append(adbus_dir)

        # Preamble (32 bits of 1s) to ensure the PHY is ready
        preamble = b'\xFF\xFF\xFF\xFF'

        # Build the 16-bit MDIO frame control word
        mixed_op_16bit           = 0
        turn_around_2bit         = 0x02  # Turnaround is always '10' for MDIO
        mixed_op_16bit          |= (mdio_clause      << 14) & config.IEEE8023_MDIO_16bit_BitField_AndMask.Start
        mixed_op_16bit          |= (op_code          << 12) & config.IEEE8023_MDIO_16bit_BitField_AndMask.OperationCode
        mixed_op_16bit          |= (phy_addr         << 7 ) & config.IEEE8023_MDIO_16bit_BitField_AndMask.phy_reg_addr
        mixed_op_16bit          |= (reg_addr         << 2 ) & config.IEEE8023_MDIO_16bit_BitField_AndMask.port_dev_addr
        mixed_op_16bit          |= (turn_around_2bit << 0)  & config.IEEE8023_MDIO_16bit_BitField_AndMask.TurnAround

        if op_code == config.IEEE8023_MDIO_OperationCode.Write or op_code == config.IEEE8023_MDIO_OperationCode.Address:
            # For Write and Address operations, we send the preamble, control word, and data in one go.
            command = bytearray()
            command.append(config.FTx232H_DataShiftingCommand.MSB_Falling_Edge_Clock_Byte_Out)
            command.append(0x07)  # LengthL: 8 bytes (preamble + op_word + data)
            command.append(0x00)  # LengthH
            command.extend(preamble)
            command.append( (mixed_op_16bit >> 8) & 0xFF)
            command.append( (mixed_op_16bit >> 0) & 0xFF)
            command.append( (data_to_send   >> 8) & 0xFF)
            command.append( (data_to_send   >> 0) & 0xFF)
            buffer.extend(command)
        elif op_code == config.IEEE8023_MDIO_OperationCode.Read or op_code == config.IEEE8023_MDIO_OperationCode.PostReadIncrementAddress:
            if self.com.device_type == ftd2xx.defines.DEVICE_232H:
                # For Read operations, we first send the preamble and control word.
                command = bytearray()
                command.append(config.FTx232H_DataShiftingCommand.MSB_Falling_Edge_Clock_Byte_Out)
                command.append(0x05)  # LengthL: 6 bytes (preamble + op_word)
                command.append(0x00)  # LengthH
                command.extend(preamble)
                command.append( (mixed_op_16bit >> 8) & 0xFF)
                command.append( (mixed_op_16bit >> 0) & 0xFF)
                adbus_val = config.FTx232H_ADBUS_Value.SDAhi_SCLlo       | config.FTx232H_GPIO_Value.LowData
                command.append(config.FTx232H_SetReadDataBitsCommand.SetDataBitsLowByte)
                command.append(adbus_val)
                command.append(adbus_dir)
                command.append(config.FTx232H_DataShiftingCommand.MSB_Rising_Edge_Clock_Byte_In)
                command.append(0x01)
                command.append(0x00)
                buffer.extend(command)
            else:
                command = bytearray()
                command.append(config.FTx232H_DataShiftingCommand.MSB_Falling_Edge_Clock_Byte_Out)
                command.append(0x04)  # LengthL: 5 bytes (preamble + op_word)
                command.append(0x00)  # LengthH
                command.extend(preamble)
                command.append( (mixed_op_16bit >> 8) & 0xFF)
                command.append(config.FTx232H_DataShiftingCommand.MSB_Falling_Edge_Clock_Bit_Out)
                command.append(0x05)
                command.append( (mixed_op_16bit >> 0) & 0xFC)
                adbus_val = config.FTx232H_ADBUS_Value.SDAlo_SCLlo       | config.FTx232H_GPIO_Value.LowData
                adbus_dir = config.FTx232H_ADBUS_Direction.SDAin_SCLout  | config.FTx232H_GPIO_Value.LowDirection
                command.append(config.FTx232H_SetReadDataBitsCommand.SetDataBitsLowByte)
                command.append(adbus_val)
                command.append(adbus_dir)
                command.append(config.FTx232H_DataShiftingCommand.MSB_Falling_Edge_Clock_Bit_Out)
                command.append(0x00)
                command.append(0x80)
                adbus_dir = config.FTx232H_ADBUS_Direction.SDAout_SCLout  | config.FTx232H_GPIO_Value.LowDirection
                command.append(config.FTx232H_SetReadDataBitsCommand.SetDataBitsLowByte)
                command.append(adbus_val)
                command.append(adbus_dir)
                command.append(config.FTx232H_DataShiftingCommand.MSB_Falling_Edge_Clock_Bit_Out)
                command.append(0x00)
                command.append(0x00)
                adbus_dir = config.FTx232H_ADBUS_Direction.SDAin_SCLout  | config.FTx232H_GPIO_Value.LowDirection
                command.append(config.FTx232H_SetReadDataBitsCommand.SetDataBitsLowByte)
                command.append(adbus_val)
                command.append(adbus_dir)
                command.append(config.FTx232H_DataShiftingCommand.MSB_Rising_Edge_Clock_Byte_In)
                command.append(0x01)
                command.append(0x00)
                buffer.extend(command)

        # Set GPIOs to idle state (MDC and MDIO high)
        adbus_val = config.FTx232H_ADBUS_Value.SDAhi_SCLhi       | config.FTx232H_GPIO_Value.LowData
        adbus_dir = config.FTx232H_ADBUS_Direction.SDAout_SCLout | config.FTx232H_GPIO_Value.LowDirection
        buffer.append(config.FTx232H_SetReadDataBitsCommand.SetDataBitsLowByte)
        buffer.append(adbus_val)
        buffer.append(adbus_dir)

        return bytes(buffer)

    def write(self, mdio_clause, phy_addr, reg_addr, data, clause45_addr=0):
        """
        @brief Writes data to an MDIO slave device.

        This function performs an MDIO write transaction according to the specified clause.

        @param mdio_clause: The MDIO clause type (config.IEEE8023_MDIO_Clause.Clause_22 or Clause_45).
        @param phy_addr: For Clause 22, the 5-bit physical address. For Clause 45, the 5-bit port address.
        @param reg_addr: For Clause 22, the 5-bit register address. For Clause 45, the 5-bit device address.
        @param data: A 16-bit value or a list of 16-bit values to write.
        @param clause45_addr: The 16-bit register address for Clause 45 operations. Ignored for Clause 22.

        @return True if successful, False otherwise.
        """
        try:
            if not isinstance(data, list):
                data = [data]

            data_len = len(data)

            if mdio_clause == config.IEEE8023_MDIO_Clause.Clause_22:
                if reg_addr > 0x1F:
                    logging.error(f"Clause 22 can only access register range 0x00 ~ 0x1F, you want to access 0x{reg_addr:02X}, abort!")
                    return False
                if (reg_addr + data_len) > 0x20:
                    logging.warning(f"Clause 22 can only access register range 0x00 ~ 0x1F, data length written truncated, register address 0x{reg_addr:02X}, expect written data length : {data_len}, actual {0x20 - reg_addr}")
                    data_len = 0x20 - reg_addr

            elif mdio_clause == config.IEEE8023_MDIO_Clause.Clause_45:
                if (clause45_addr + data_len) > 0x10000:
                    logging.warning(f"Clause 45 can only access register range 0x0000 ~ 0xFFFF, data length written truncated, register address 0x{clause45_addr:04X}, expect written data length : {data_len}, actual {0x10000 - clause45_addr}")
                    data_len = 0x10000 - clause45_addr

            MAX_BUFFER_SIZE = config.MAX_FTDI_USB_BUFFER_SIZE  # Safe buffer size for USB transfer
            full_command = bytearray()
            for i in range(data_len):
                if mdio_clause == config.IEEE8023_MDIO_Clause.Clause_22:
                    # For Clause 22, the register address is incremented for each write.
                    command = self._generate_mdio_setup_command(
                        mdio_clause, config.IEEE8023_MDIO_OperationCode.Write, phy_addr, reg_addr + i, data[i]
                    )
                    full_command.extend(command)
                elif mdio_clause == config.IEEE8023_MDIO_Clause.Clause_45:
                    # For Clause 45, each write requires an Address frame followed by a Write frame.
                    # Address frame: Sets the 16-bit register address.
                    addr_command = self._generate_mdio_setup_command(
                        mdio_clause, config.IEEE8023_MDIO_OperationCode.Address, phy_addr, reg_addr, clause45_addr + i
                    )
                    full_command.extend(addr_command)
                    # Write frame: Writes the data to the previously addressed register.
                    write_command = self._generate_mdio_setup_command(
                        mdio_clause, config.IEEE8023_MDIO_OperationCode.Write, phy_addr, reg_addr, data[i]
                    )
                    full_command.extend(write_command)

                # If reaching the last one or the next step buffer size (assume one step needs 160 bytes) exceeds the max allowed buffer size, we send it immediately; the left part will transfer next time.
                if (len(full_command) + 160) > MAX_BUFFER_SIZE or (i + 1) == data_len:
                    full_command.append(config.FTx232H_Instructions.SendImmediate)
                    # Read all buffer and drop them before write our data
                    self.com.ReadAllMPSSEBuffer()
                    # Send the entire command buffer to the FTDI device.
                    if len(full_command) != self.com.write(bytes(full_command)):
                        logging.error("Failed to write MDIO data chunk.")
                        return False
                    full_command = bytearray()

            return True
        except Exception as e:
            logging.error(f"An error occurred during MDIO write: {e}", exc_info=True)
            return False


    def read(self, mdio_clause, phy_addr, reg_addr, num_words, clause45_addr=0):
        """
        @brief Reads data from an MDIO slave device.

        This function performs an MDIO read transaction according to the specified clause.

        @param mdio_clause: The MDIO clause type (config.IEEE8023_MDIO_Clause.Clause_22 or Clause_45).
        @param phy_addr: For Clause 22, the 5-bit physical address. For Clause 45, the 5-bit port address.
        @param reg_addr: For Clause 22, the 5-bit register address. For Clause 45, the 5-bit device address.
        @param num_words: The number of 16-bit words to read.
        @param clause45_addr: The 16-bit register address for Clause 45 operations. Ignored for Clause 22.

        @return A list of 16-bit integers read from the device, or None on failure.
        """
        if mdio_clause == config.IEEE8023_MDIO_Clause.Clause_22:
            if reg_addr > 0x1F:
                logging.error(f"Clause 22 can only access register range 0x00 ~ 0x1F, you want to access 0x{reg_addr:02X}, abort!")
                return None
            if (reg_addr + num_words) > 0x20:
                logging.warning(f"Clause 22 can only access register range 0x00 ~ 0x1F, data length read truncated, register address 0x{reg_addr:02X}, expect read data length : {num_words}, actual {0x20 - reg_addr}")
                num_words = 0x20 - reg_addr

        elif mdio_clause == config.IEEE8023_MDIO_Clause.Clause_45:
            if (clause45_addr + num_words) > 0x10000:
                logging.warning(f"Clause 45 can only access register range 0x0000 ~ 0xFFFF, data length read truncated, register address 0x{clause45_addr:04X}, expect read data length : {num_words}, actual {0x10000 - clause45_addr}")
                num_words = 0x10000 - clause45_addr

        full_command    = bytearray()
        MAX_BUFFER_SIZE = config.MAX_FTDI_USB_BUFFER_SIZE  # Safe buffer size for USB transfer
        all_read_data   = bytearray()
        words_to_read_in_chunk = 0

        self.com.ReadAllMPSSEBuffer() # Flush buffer first

        if mdio_clause == config.IEEE8023_MDIO_Clause.Clause_45:
            # For Clause 45, we first send an Address frame to set the starting register address.
            addr_command = self._generate_mdio_setup_command(
                mdio_clause, config.IEEE8023_MDIO_OperationCode.Address, phy_addr, reg_addr, clause45_addr
            )
            full_command.extend(addr_command)

        for i in range(num_words):
            # For Clause 22, we send a Read frame for each word, incrementing the register address.
            if mdio_clause == config.IEEE8023_MDIO_Clause.Clause_22:
                command = self._generate_mdio_setup_command(
                    mdio_clause, config.IEEE8023_MDIO_OperationCode.Read, phy_addr, reg_addr + i
                )
                full_command.extend(command)
            #  For Clause 45, then, we send Post-Read-Increment-Address frames to read the data.
            elif mdio_clause == config.IEEE8023_MDIO_Clause.Clause_45:
                read_command = self._generate_mdio_setup_command(
                    mdio_clause, config.IEEE8023_MDIO_OperationCode.PostReadIncrementAddress, phy_addr, reg_addr
                )
                full_command.extend(read_command)

            words_to_read_in_chunk += 1

            # If reaching the last one or the next step buffer size (assume one step needs 160 bytes) exceeds the max allowed buffer size, we send it immediately; the left part will transfer next time.
            if (len(full_command) + 160) > MAX_BUFFER_SIZE or (i + 1) == num_words:
                full_command.append(config.FTx232H_Instructions.SendImmediate)
                # Read all buffer and drop them before write our data
                self.com.ReadAllMPSSEBuffer()
                # Send the entire command buffer to the FTDI device.
                if len(full_command) != self.com.write(bytes(full_command)):
                    logging.error("Failed to send MDIO read command chunk.")
                    return None

                self.com.wait_for_rx_buffer_ready()
                read_data = self.com.ReadAllMPSSEBuffer()

                if len(read_data) < words_to_read_in_chunk * 2:
                    logging.warning(f"Not enough data received from the device. Expected {(words_to_read_in_chunk * 2):< 8} bytes, received {len(read_data):< 8} bytes")
                    # Continue and parse what we have, or return None?
                    # For now, let's be strict.
                    return None

                all_read_data.extend(read_data)
                full_command = bytearray()
                words_to_read_in_chunk = 0

        values = []
        for i in range(num_words):
            val = int.from_bytes(all_read_data[i*2:i*2+2], 'big')
            values.append(val)

        return values
