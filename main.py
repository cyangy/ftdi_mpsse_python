"""
This script demonstrates the usage of the MpsseMdio and MpsseI2c classes
for MDIO and I2C communication using an FTDI MPSSE-enabled device.
Code is generate by Google Gemini https://gemini.google.com/

Before running:
1. Ensure you have the ftd2xx Python library installed (`pip install ftd2xx==1.3.3`), 1.3.3 is the last version support Python 3.7.
2. Connect your FTDI device (e.g., FT232H, FT2232H) to your system.
3. Update the 'device_description' variable with the correct description of your FTDI device.
   You can find this in your system's device manager or by using FTDI's D2XX utilities.
4. Ensure the clock speed (clock_speed_khz) is appropriate for your hardware setup.
   For MDIO, typical speeds are 4 MHz or 10 MHz. For I2C, typical speeds are 100 kHz or 400 kHz, But consider the reliability of data transfer (the I2C target needs time to process data; too fast clock may cause data corruption); 10 kHz may be the best choice.
5. Connect your MDIO and/or I2C slave devices to the FTDI pins as follows:
   - MDIO: AD0 (MDC), AD1+AD2 (MDIO)
   - I2C : AD0 (SCL), AD1+AD2 (SDA)
"""
import logging
import mpsse_config as config
from   mpsse_mdio import MpsseMdio
from   mpsse_i2c import MpsseI2c
import random

def mdio_example():
    """
    Demonstrates MDIO communication using the MpsseMdio class.
    This example includes both Clause 45 and Clause 22 read/write operations.
    """
    logging.info("\n----- MDIO Example ----- ")
    # Replace with your device description (e.g., "Dual RS232-HS A", "FT232H")
    device_description = "Dual RS232-HS A"
    # MDIO clock speed in kHz (e.g., 4000 for 4 MHz, 10000 for 10 MHz)
    mdio_clock_speed_khz = 4000.0

    mdio = None  # Initialize mdio to None
    try:
        # Create an instance of the MpsseMdio class
        mdio = MpsseMdio(device_description, clock_speed_khz=mdio_clock_speed_khz)
        mdio.open()
        logging.info("MDIO device opened and configured.")

        # --- Clause 45 MDIO Example ---
        # Clause 45 uses a Port Address (Prtad) and Device Address (Devad)
        # followed by a 16-bit register address for addressing.
        port_address_45           = 0x07  # Example Port Address (Prtad)
        device_address_45         = 0x01  # Example Device Address (Devad)
        # This is the 16-bit register address within the selected device
        address_for_clause45_only = 0xAC02  #We chose the CDB Payload area, due to it is can write/read any 16bit data https://www.gigalight.com/downloads/standards/cfp-msa-management-interface-specification.pdf#pages=58
        # Random uint16 data to write and read
        data_to_write_45          = [random.randint(0, 65535) for _ in range(0xFF)]
        logging.info(f"Writing to Clause 45 device... "
                     f"Port Address: 0x{port_address_45:01X}, Device Address: 0x{device_address_45:01X}, "
                     f"Register Address: 0x{address_for_clause45_only:04X}")
        mdio.write(config.IEEE8023_MDIO_Clause.Clause_45,
                   port_address_45,
                   device_address_45,
                   data_to_write_45,
                   clause45_addr=address_for_clause45_only)

        num_words_to_read_45 = len(data_to_write_45)
        logging.info(f"Reading {num_words_to_read_45:<8} words from Clause 45 device... "
                     f"Port Address: 0x{port_address_45:01X}, Device Address: 0x{device_address_45:01X}, "
                     f"Register Address: 0x{address_for_clause45_only:04X}")
        read_data_45 = mdio.read(config.IEEE8023_MDIO_Clause.Clause_45,
                                port_address_45,
                                device_address_45,
                                num_words_to_read_45,
                                clause45_addr=address_for_clause45_only)
        logging.info(f"Wrote data (Clause 45): {', '.join([f'0x{d:04X}' for d in data_to_write_45])}")
        logging.info(f"Read  data (Clause 45): {', '.join([f'0x{d:04X}' for d in read_data_45])}")
        if read_data_45 == data_to_write_45:
            logging.info("Clause 45 Read data matches written data.")
        else:
            logging.error("Clause 45 Read data does not match written data.")

        # --- Clause 22 MDIO Example ---
        # Clause 22 uses a 5-bit PHY Address (PhyAD) and a 5-bit Register Address (RegAD).
        phy_address_22   = 0x01  # Example PHY Address
        reg_address_22   = 0x00  # Example Register Address (e.g., Control Register)
        data_to_write_22 = [random.randint(0, 65535) for _ in range(4)] # Example data to write

        logging.info(f"Writing to Clause 22 device... "
                     f"PHY Address: 0x{phy_address_22:01X}, Register Address: 0x{reg_address_22:02X}")
        mdio.write(config.IEEE8023_MDIO_Clause.Clause_22,
                   phy_address_22,
                   reg_address_22,
                   data_to_write_22)

        num_words_to_read_22 = len(data_to_write_22)
        logging.info(f"Reading {num_words_to_read_22} words from Clause 22 device... "
                     f"PHY Address: 0x{phy_address_22:01X}, Register Address: 0x{reg_address_22:02X}")
        read_data_22 = mdio.read(config.IEEE8023_MDIO_Clause.Clause_22,
                                 phy_address_22,
                                 reg_address_22,
                                 num_words_to_read_22)
        logging.info(f"Wrote data (Clause 22): {', '.join([f'0x{d:04X}' for d in data_to_write_22])}")
        logging.info(f"Read  data (Clause 22): {', '.join([f'0x{d:04X}' for d in read_data_22])}")
        if read_data_22 == data_to_write_22:
            logging.info("Clause 22 Read data matches written data.")
        else:
            logging.error("Clause 22 Read data does not match written data.")

    except Exception as e:
        logging.error(f"An error occurred during MDIO communication: {e}", exc_info=True)
    finally:
        # Ensure the device is closed, even if errors occur
        if mdio:
            mdio.close()
            logging.info("MDIO device closed.")

def i2c_example():
    """
    Demonstrates I2C communication using the MpsseI2c class.
    This example includes both write and read operations to an I2C slave device.
    """
    logging.info("\n----- I2C Example ----- ")
    # Replace with your device description (e.g., "Dual RS232-HS A", "FT232H")
    device_description = "Dual RS232-HS A"
    # I2C clock speed in kHz (e.g., 100 for Standard Mode, 400 for Fast Mode)
    i2c_clock_speed_khz = 50.0

    i2c = None  # Initialize i2c to None
    try:
        # Create an instance of the MpsseI2c class
        i2c = MpsseI2c(device_description, clock_speed_khz=i2c_clock_speed_khz)
        i2c.open()
        logging.info("I2C device opened and configured.")

        slave_address           = 0xA0  #8bit slave address
        register_address        = 0x80
        page_select_reg_address = 0x7F
        page_address            = 0xA0 # We chose the CDB Extended Payload area, due to it is can write/read any 8bit data https://www.oiforum.com/wp-content/uploads/OIF-CMIS-05.3.pdf#pages=286
        data_to_write           = [page_address]
        # --- SFF-8431 Write Example --- Page Select
        logging.info(f"Writing to SFF-8431 device... "
                     f"Slave Address: 0x{slave_address:02X}, Register Address: 0x{page_select_reg_address:02X}")
        if i2c.sff_8431_write(slave_address, page_select_reg_address, data_to_write):
            logging.info(f"Wrote data to SFF-8431: {', '.join([f'0x{d:02X}' for d in data_to_write])}")
        else:
            logging.error("Failed to write to SFF-8431 device.")
        # --- SFF-8431 Write Example --- Data Write
        data_to_write = [random.randint(0, 255) for _ in range(0x20)]
        logging.info(f"Writing to SFF-8431 device... "
                     f"Slave Address: 0x{slave_address:02X}, Register Address: 0x{register_address:02X}")
        if i2c.sff_8431_write(slave_address, register_address, data_to_write):
            logging.info(f"Wrote data to  SFF-8431: {', '.join([f'0x{d:02X}' for d in data_to_write])}")
        else:
            logging.error("Failed to write to SFF-8431 device.")
        # --- SFF-8431 Read Example --- Data Read
        num_bytes_to_read = len(data_to_write)
        logging.info(f"Reading {num_bytes_to_read} bytes from SFF-8431 device... "
                     f"Slave Address: 0x{slave_address:02X}, Register Address: 0x{register_address:02X}")
        read_data = i2c.sff_8431_read(slave_address, register_address, num_bytes_to_read)
        if read_data is not None:
            logging.info(f"Read data from SFF-8431: {', '.join([f'0x{d:02X}' for d in read_data])}")
            if bytearray(read_data) == bytearray(data_to_write):
                logging.info("SFF-8431 Read data matches written data.")
            else:
                logging.error("SFF-8431 Read data does not match written data.")
        else:
            logging.error("Failed to read from SFF-8431 device.")

        mem_addr = None
        # --- I2C Write Example --- Page Select
        data_to_write           = [page_select_reg_address, page_address]
        logging.info(f"Writing to I2C device... "
                     f"Slave Address: 0x{slave_address:02X}, "
                     f"Memory Address: {', '.join([f'0x{addr:02X}' for addr in mem_addr]) if mem_addr else 'N/A'}")
        if i2c.write(slave_address, mem_addr , data_to_write ):
            logging.info(f"Wrote data: {', '.join([f'0x{d:02X}' for d in data_to_write])}")
        else:
            logging.error("Failed to write data to I2C device.")

        # --- I2C Write Example --- Data Write
        data_to_write           = [random.randint(0, 255) for _ in range(0x20)]
        logging.info(f"Writing to I2C device... "
                     f"Slave Address: 0x{slave_address:02X}, "
                     f"Memory Address: {', '.join([f'0x{addr:02X}' for addr in mem_addr]) if mem_addr else 'N/A'}")
        if i2c.write(slave_address, mem_addr, [register_address] + data_to_write ):
            logging.info(f"Wrote data: {', '.join([f'0x{d:02X}' for d in data_to_write])}")
        else:
            logging.error("Failed to write data to I2C device.")
        # --- I2C Read Example ---
        mem_addr = [register_address]
        num_bytes_to_read = len(data_to_write)
        logging.info(f"Reading {num_bytes_to_read:<8} bytes from I2C device... "
                     f"Slave Address: 0x{slave_address:02X}, "
                     f"Starting Memory Address: {', '.join([f'0x{addr:02X}' for addr in mem_addr]) if mem_addr else 'N/A'}")
        read_data = i2c.read(slave_address, mem_addr, num_bytes_to_read)
        if read_data is not None:
            logging.info(f"Read data : {', '.join([f'0x{d:02X}' for d in read_data])}")
            if bytearray(read_data) == bytearray(data_to_write):
                logging.info("Read data matches written data.")
            else:
                logging.error("Read data does not match written data.")
        else:
            logging.error("Failed to read data from I2C device.")

    except Exception as e:
        logging.error(f"An error occurred during I2C communication: {e}", exc_info=True)
    finally:
        # Ensure the device is closed, even if errors occur
        if i2c:
            i2c.close()
            logging.info("I2C device closed.")

if __name__ == "__main__":
    # Configure basic logging
    logging.basicConfig(level=logging.INFO,
                        format='%(asctime)s - %(levelname)s - %(message)s')

    # Run MDIO example
    mdio_example()

    # Run I2C example
    i2c_example()
