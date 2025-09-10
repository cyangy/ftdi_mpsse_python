"""
@file mpsse_config.py
@brief This file contains the definitions for MPSSE (Multi-Protocol Synchronous Serial Engine) commands
and constants for FTDI devices.

It includes definitions for data shifting, GPIO control, clock management, and other MPSSE operations,
primarily based on FTDI's AN_108 application note. This file serves as a central repository for
all the constants and enums used across the I2C and MDIO modules.
"""
from enum import IntEnum

# =================================================================================================
# MPSSE General Commands and Constants
# =================================================================================================

class FTx232H_BadCommands(IntEnum):
    """
    Defines bad commands sent by the host. If the MPSSE sees a command that is not recognized,
    it will send back 0xFA followed by the byte that was not recognized.

    These commands are typically used for debugging or verifying that the MPSSE is responsive.

    Reference:
        AN_108_Command_Processor_for_MPSSE_and_MCU_Host_Bus_Emulation_Modes.pdf, Section 3.1
    """
    BadCommands_AA = 0xAA  # Command to check for bad commands; MPSSE echoes 0xFA followed by this byte.
    BadCommands_AB = 0xAB  # Command to check for bad commands; MPSSE echoes 0xFA followed by this byte.

class FTx232H_DataShiftingCommand(IntEnum):
    """
    Data shifting commands for MSB-first operations. These commands control the clocking of data
    in and out of the FTDI device for various synchronous serial protocols like SPI, JTAG, and I2C.

    The commands specify whether to clock out/in bytes or bits, and on which clock edge (rising/falling).

    Reference:
        AN_108_Command_Processor_for_MPSSE_and_MCU_Host_Bus_Emulation_Modes.pdf, Section 3.2, 3.3
    """
    MSB_Rising_Edge_Clock_Byte_Out  = 0x10  # Clock out bytes, MSB first, on rising edge.
    MSB_Falling_Edge_Clock_Byte_Out = 0x11  # Clock out bytes, MSB first, on falling edge.
    MSB_Rising_Edge_Clock_Bit_Out   = 0x12  # Clock out bits, MSB first, on rising edge.
    MSB_Falling_Edge_Clock_Bit_Out  = 0x13  # Clock out bits, MSB first, on falling edge.
    MSB_Rising_Edge_Clock_Byte_In   = 0x20  # Clock in bytes, MSB first, on rising edge.
    MSB_Falling_Edge_Clock_Byte_In  = 0x24  # Clock in bytes, MSB first, on falling edge.
    MSB_Rising_Edge_Clock_Bit_In    = 0x22  # Clock in bits, MSB first, on rising edge.
    MSB_Falling_Edge_Clock_Bit_In   = 0x26  # Clock in bits, MSB first, on falling edge.

class FTx232H_SetReadDataBitsCommand(IntEnum):
    """
    Commands to set and read the state of the high and low byte data bits (ADBUS and ACBUS).
    These commands are used to control the direction and value of the GPIO pins on the FTDI device.

    The low byte corresponds to ADBUS (pins AD0-AD7), and the high byte corresponds to ACBUS (pins AC0-AC7).

    Reference:
        AN_108, Section 3.6 Set / Read Data Bits High / Low Bytes, Page 18/30.
    """
    SetDataBitsLowByte   = 0x80  # Set the states and directions of the ADBUS pins (AD0-AD7).
    SetDataBitsHighByte  = 0x82  # Set the states and directions of the ACBUS pins (AC0-AC7).
    ReadDataBitsLowByte  = 0x81  # Read the current states of the ADBUS pins (AD0-AD7).
    ReadDataBitsHighByte = 0x83  # Read the current states of the ACBUS pins (AC0-AC7).

class FTx232H_LoopbackCommand(IntEnum):
    """
    Commands to enable or disable the internal loopback feature of the MPSSE.
    When enabled, the TDI/DO (data out) pin is internally connected to the TDO/DI (data in) pin.
    This is useful for self-testing the MPSSE functionality without external hardware.

    Reference:
        AN_108, Section 3.7 Loopback Commands, Page 19/30
    """
    Enable  = 0x84  # Enable loopback mode.
    Disable = 0x85  # Disable loopback mode.

class FTx232H_Instructions(IntEnum):
    """
    Miscellaneous instructions for the MPSSE. These are single-byte commands that perform specific actions.

    Reference:
        AN_108, Section 5.1 Send Immediate
    """
    SendImmediate = 0x87  # Instructs the MPSSE to immediately send any data in its transmit buffer
                          # to the host. This is crucial for synchronous operations where the host
                          # needs to read data immediately after sending commands.

class FTx232H_ClockCommand(IntEnum):
    """
    Clock control commands for FTx232H, FT2232H & FT4232H devices.
    These commands allow fine-tuning of the MPSSE clock generation.

    Reference:
        AN_108, Section 6
    """
    SetClockDivisor        = 0x86  # Sets the clock divisor for the MPSSE clock.
                                   # The clock frequency is derived from a 60MHz or 30MHz internal clock.
    DisableClockDividerBy5 = 0x8A  # Disables the internal /5 clock divider, resulting in a 60MHz base clock.
    EnableClockDividerBy5  = 0x8B  # Enables the internal /5 clock divider, resulting in a 12MHz base clock.
    Enable3PhaseClock      = 0x8C  # Enables 3-phase clocking, often used for I2C to allow data
                                   # to be valid on both clock edges.
    Disable3PhaseClock     = 0x8D  # Disables 3-phase clocking.
    EnableAdaptiveClock    = 0x96  # Enables adaptive clocking (clock stretching), where the MPSSE
                                   # waits for the slave to release the clock line. Useful for I2C.
    DisableAdaptiveClock   = 0x97  # Disables adaptive clocking.

class FTx232H_DriveZeroCommand(IntEnum):
    """
    Command to control the "Drive-Zero" feature on FT232H devices.
    This feature ensures that specified I/O lines are actively driven to a logic 0
    when configured as outputs. This is important for open-drain protocols like I2C.

    Reference:
        AN_108, Section 7
    """
    DriveZero = 0x9E  # Drive the I/O lines to a logic 0.

class FTx232H_ADBUS_Direction(IntEnum):
    """
    Defines the direction of the ADBUS pins (AD0-AD7). A '1' in the corresponding bit
    position sets the pin as an output, while '0' sets it as an input.
    The low byte represents the direction of ADBUS pins.

    For I2C: AD0=SCL, AD1=SDA_DataIn, AD2=SDA_DataOut
    """
    SDAin_SCLin   = 0x00  # 0b0000 Both SDA and SCL are inputs.
    SDAin_SCLout  = 0x01  # 0b0001 SDA is input, SCL is output.
    SDAout_SCLout = 0x03  # 0b0011 Both SDA and SCL are outputs.
    SDAout_SCLin  = 0x02  # 0b0010 SDA is output, SCL is input.

class FTx232H_ADBUS_Value(IntEnum):
    """
    Defines the logic values for the ADBUS pins (AD0-AD7) when they are configured as outputs.
    The low byte represents the value of ADBUS pins.

    For I2C: AD0=SCL, AD1=SDA_DataIn, AD2=SDA_DataOut
    """
    SDAhi_SCLhi = 0x03  # 0b0011 SDA high, SCL high. (I2C idle state)
    SDAlo_SCLhi = 0x01  # 0b0001 SDA low, SCL high. (Part of I2C START condition)
    SDAlo_SCLlo = 0x00  # 0b0000 SDA low, SCL low.
    SDAhi_SCLlo = 0x02  # 0b0010 SDA high, SCL low. (Part of I2C STOP condition)

class FTx232H_GPIO_Value(IntEnum):
    """
    Defines default values and directions for general purpose I/O (GPIO) pins
    on the FTDI device, specifically for the lower byte (ADBUS).
    """
    LowData      = 0x00  # Default data value for low byte GPIO (all low).
    LowDirection = 0x00  # Default direction for low byte GPIO (all inputs).

class FTDI_MPSSE_COMMON_ERROR_CODE(IntEnum):
    """
    Defines common error codes related to MPSSE operations and FTDI device interaction.
    These codes help in identifying the cause of communication failures.
    """
    No_Error                     = 0     # No error
    DeviceOpenFailed             = 1     # Failed to open the FTDI device.
    DeviceCloseFailed            = 2     # Failed to close the FTDI device.
    MPSSE_InitializationFailed   = 3     # Failed to initialize the MPSSE.
    NotAllBufferPurged           = 4     # Not all buffers were purged.
    GetQueueStatusFailed         = 5     # Failed to get the queue status.
    RxBufferNotReadyInTimeWindow = 6     # Rx buffer not ready within the specified time window.
    BufferLengthNotEnough        = 7     # Buffer length is not enough for the operation.
    ReadAll_MPSSE_BufferTimeout  = 8     # Timeout while reading the MPSSE buffer.

MAX_FTDI_USB_BUFFER_SIZE = 61440  # Maximum buffer size for FTDI USB communication (60 KB).
                                  # This limits the amount of data that can be sent/received
                                  # in a single USB transfer.

# =================================================================================================
# MDIO (Management Data Input/Output) Specific Constants
# =================================================================================================

class IEEE8023_MDIO_Clause(IntEnum):
    """
    Defines the MDIO clause type as per IEEE 802.3 standard.
    This specifies the addressing and frame format for MDIO transactions.

    IEEE Std 802.3-2015 IEEE Standard for Ethernet
    https://www.onetel.de/wp-content/uploads/2016/11/802.3-2015_SECTION2.pdf#page=74  Table 22-12—Management frame format
    https://www.onetel.de/wp-content/uploads/2016/11/802.3-2015_SECTION4.pdf#page=266 Table 45-222—Extensions to management frame format for indirect access
    """
    Clause_22 = 0x01  # Clause 22 for standard MDIO operations (5-bit PHY and Register addresses).
    Clause_45 = 0x00  # Clause 45 for extended MDIO operations (Port and Device addresses, 16-bit register addresses).

class IEEE8023_MDIO_OperationCode(IntEnum):
    """
    Defines the operation codes for MDIO management frames.
    These codes are part of the MDIO frame header and specify the type of operation
    (e.g., read, write, address).
    """
    Address                  = 0x00  # 0b00: Address frame (for Clause 45, sets the 16-bit register address).
    Write                    = 0x01  # 0b01: Write operation.
    Read                     = 0x03  # 0b11: Read operation.
    PostReadIncrementAddress = 0x02  # 0b10: Post-read increment address (for Clause 45, reads and increments address).

class IEEE8023_MDIO_16bit_BitField_AndMask(IntEnum):
    """
    Defines bit masks for constructing the 16-bit control field in an MDIO frame.
    These masks help in correctly positioning and extracting different fields
    (Start, Operation Code, PHY/Register Address, Port/Device Address, Turnaround)
    within the 16-bit MDIO frame header.
    """
    Start         = (0x03 << 14)  # Start of frame (ST) bits (D15..D14).
    OperationCode = (0x03 << 12)  # Operation code (OP) bits (D13..D12).
    phy_reg_addr  = (0x1F << 7)   # PHY/Register address bits (D11..D7).
    port_dev_addr = (0x1F << 2)   # Port/Device address bits (D6..D2).
    TurnAround    = (0x03 << 0)   # Turnaround (TA) bits (D1..D0).

MIN_LENGTH_MPSSE_MDIO_SETUP_COMMAND = 40  # Minimum buffer length required for generating an MDIO setup command.
                                          # This ensures enough space for all MPSSE commands and data.

class FTDI_MPSSE_MDIO_ERROR_CODE(IntEnum):
    """
    Defines specific error codes related to MPSSE MDIO operations.
    These codes provide more granular information about MDIO-specific failures.
    """
    No_Error                                = 0      # No error.
    MDIO_BadCommandsEchoFail                = 2001   # FTDI Bad Command Echo fail.
    MDIO_Configure_Failed                   = 2002   # MDIO function configuration failed.
    MDIO_BufferLengthNotEnough              = 2003   # Buffer length not enough for the operation.
    MDIO_Clause22_RegisterAddressOutOfRange = 2004   # MDIO Clause 22 register out of range.
    MDIO_Clause22_DataLengthOutOfRange      = 2005   # MDIO Clause 22 data length out of range.
    MDIO_Clause45_DataLengthOutOfRange      = 2006   # MDIO Clause 45 data length out of range.
    MDIO_WriteFailed                        = 2007   # MDIO Write operation failed.
    MDIO_ReadFailed                         = 2008   # MDIO Read operation failed.

# =================================================================================================
# I2C (Inter-Integrated Circuit) Specific Constants
# =================================================================================================

class FTDI_MPSSE_I2C_ERROR_CODE(IntEnum):
    """
    Defines specific error codes related to MPSSE I2C operations.
    These codes provide more granular information about I2C-specific failures.
    """
    No_Error                     = 0      # No error.
    I2C_BadCommandsEchoFailed    = 1001   # FTDI Bad Command Echo fail.
    I2C_Not_Configured           = 1002   # I2C function not configured. `config_i2c` must be called first.
    I2C_Configure_Failed         = 1003   # I2C function configuration failed.
    I2C_Insufficient_Buffer_Size = 1004   # Buffer size is not enough for the operation.
    I2C_Read_Failed              = 1005   # I2C Read operation failed.
    I2C_Write_Failed             = 1006   # I2C Write operation failed.
    I2C_NACK_Detected            = 1007   # I2C NACK (Not Acknowledge) detected.
    Memory_Allocation_Failed     = 1008   # Memory allocation failed.

I2C_MIN_SETUP_CYCLES = 30  # Defines the minimum number of setup cycles for I2C start and stop conditions.
                           # These cycles ensure proper timing and signal transitions for I2C.
