# Python Interface for FTDI MPSSE (I2C and MDIO)

## Disclaimer

**This project is no longer actively maintained.** It is provided as-is for reference and educational purposes. Feel free to fork and modify it for your own needs.

## Description

This Python library provides a high-level interface for controlling FTDI devices (like FT232H, FT2232H) in MPSSE (Multi-Protocol Synchronous Serial Engine) mode. It allows you to communicate with I2C and MDIO slave devices from your Python scripts. While [PyFtdi](https://eblot.github.io/pyftdi) is an excellent, comprehensive library, it relies on libusb, which can be inconvenient to set up on some platforms. This project aims to provide a simpler, more direct approach using the native FTDI D2XX driver for I2C and MDIO communication.

This code was implemented by [Google Gemini](https://gemini.google.com/), a large language model from Google. It was originally generated with the assistance of Google Gemini and has been modified to suit the project's needs.

## Features

*   **I2C Master:**
    *   Write and read operations.
    *   Configurable clock speed.
    *   Support for clock stretching.
*   **MDIO Master:**
    *   Clause 22 and Clause 45 read/write operations.
    *   Configurable clock speed.
*   **Low-Level MPSSE Communication:**
    *   Provides a foundational layer for interacting with the FTDI D2XX driver.

## Dependencies

*   **Python 3.7+**
*   **ftd2xx:** `pip install ftd2xx==1.3.3` (Version 1.3.3 is the last version to support Python 3.7)

## Hardware Prerequisites

*   An FTDI device with MPSSE support (e.g., FT232H, FT2232H, FT4232H).
*   The appropriate FTDI D2XX drivers installed for your operating system.
*   Please refer to [PyFtdi I2C Wiring](https://eblot.github.io/pyftdi/api/i2c.html#wiring) for both I2C and MDIO wiring.

## Usage

The `main.py` includes the MDIO and I2C example.

## References

Here are some useful references for working with FTDI devices and the MPSSE:

### Datasheets

*   **FT232H:** [https://ftdichip.com/products/ft232h/](https://ftdichip.com/products/ft232h/)
*   **FT2232H:** [https://ftdichip.com/products/ft2232h/](https://ftdichip.com/products/ft2232h/)

### Application Notes & Guides

*   **AN_135 FTDI MPSSE Basics:** A fundamental guide to understanding and configuring the MPSSE for synchronous serial communication.
    *   [https://www.ftdichip.com/Documents/AppNotes/AN_135_MPSSE_Basics.pdf](https://www.ftdichip.com/Documents/AppNotes/AN_135_MPSSE_Basics.pdf)
*   **AN_108 Command Processor for MPSSE and MCU Host Bus Emulation Modes:** Details of the op-codes used to control the Multi Purpose Synchronous Serial Engine (MPSSE) mode.
    *   [https://www.ftdichip.com/Documents/AppNotes/AN_108_Command_Processor_for_MPSSE_and_MCU_Host_Bus_Emulation_Modes.pdf](https://www.ftdichip.com/Documents/AppNotes/AN_108_Command_Processor_for_MPSSE_and_MCU_Host_Bus_Emulation_Modes.pdf)
*   **Credo PC USB to mdio&i2c:** An example for MDIO & I2C communication over MPSSE.
    *   [https://github.com/RichardYJ/cr_mdio](https://github.com/RichardYJ/cr_mdio)
*   **LibMPSSE-I2C:** A library from FTDI that simplifies I2C communication over MPSSE.
    *   [https://ftdichip.com/software-examples/mpsse-projects/libmpsse-i2c-examples/](https://ftdichip.com/software-examples/mpsse-projects/libmpsse-i2c-examples/)
*   **AN_177 User Guide For LibMPSSE-I2C:** The official user guide for the LibMPSSE-I2C library.
*   **PyFtdi:** A comprehensive Python library for FTDI devices.
    *   [https://github.com/eblot/pyftdi](https://github.com/eblot/pyftdi)

## License

This project is licensed under the MIT License. See the [LICENSE](LICENSE) file for details.
