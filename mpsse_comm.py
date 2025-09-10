"""
@file mpsse_comm.py
@brief This module provides a low-level communication interface for FTDI devices in MPSSE mode.

It utilizes the ftd2xx Python library to interact with the FTDI chip,
providing functions for opening, closing, configuring, writing to, and reading from the device.
"""
import ftd2xx
import time
import logging


# Constants for RX buffer ready check
MIN_N_TIMES_RX_BUFFER_READY = 5    # Number of times the RX buffer size must be stable
MIN_INTERVAL_US_CHECK_RX_BUFFER = 10 # Delay in microseconds between checks

class MpsseComm:
    """
    @brief A class to handle low-level communication with an FTDI device in MPSSE mode.

    This class encapsulates the direct interaction with the FTDI D2XX driver,
    providing methods to manage the device connection and perform basic MPSSE operations.
    It serves as the foundational layer for higher-level MPSSE-based protocols like I2C and MDIO.
    """

    def __init__(self, device_description: str):
        """
        @brief Initializes the MpsseComm object.

        @param device_description: A string identifying the FTDI device. This can be
                                   a serial number, a description, or a location ID.
                                   (e.g., "FT232H", "Dual RS232-HS A", "A9007YQ0").
        """
        self.device_description = device_description
        self.ftdi_handle = None  # Stores the FTDI device handle once opened
        self.device_type = None  # Stores the type of the FTDI device (e.g., FT_DEVICE_232H)

    def open_device(self) -> bool:
        """
        @brief Opens an FTDI device for MPSSE communication.

        This method attempts to open the FTDI device identified by `device_description`.
        It mirrors the functionality of `ftdi_mpsse_open_device` in the C library.
        Upon successful opening, it stores the device handle and retrieves its type.

        @param device_description: A string identifying the FTDI device (e.g., serial number, description).

        @return True if the device was successfully opened, False otherwise.
        """
        try:
            # Attempt to open the device using ftd2xx.openEx.
            # The device_description needs to be encoded to bytes for the ftd2xx library.
            self.ftdi_handle = ftd2xx.openEx(id_str= self.device_description.encode(), flags= ftd2xx.defines.OPEN_BY_DESCRIPTION)
            logging.info(f"Successfully opened device: {self.device_description}")

            # Get device information to determine its type.
            # This information is crucial for device-specific MPSSE configurations,
            # similar to how `ftdi_device_type` is used in the C code.
            dev_info = self.ftdi_handle.getDeviceInfo()
            self.device_type = dev_info['type']
            logging.info(f"Device type: {self.device_type}")
            return True
        except ftd2xx.ftd2xx.DeviceError as e:
            logging.error(f"Failed to open device '{self.device_description}': {e}")
            self.ftdi_handle = None  # Ensure handle is None on failure
            return False

    def init_mpsse(self) -> bool:
        """
        @brief Initializes the opened FTDI device for MPSSE mode operation.

        This method configures the FTDI device for high-speed synchronous serial communication
        using the MPSSE engine. It mirrors the functionality of `ftdi_mpsse_init` in the C library.
        It performs the following steps:
        1. Resets the USB device (`FT_ResetDevice`).
        2. Sets USB transfer parameters (`FT_SetUSBParameters`).
        3. Disables event and error characters (`FT_SetChars`).
        4. Sets read and write timeouts (`FT_SetTimeouts`).
        5. Sets the latency timer for faster response (`FT_SetLatencyTimer`).
        6. Disables flow control (`FT_SetFlowControl`).
        7. Resets and then enables the MPSSE controller (`FT_SetBitMode`).
           - A 50ms delay is introduced after each `setBitMode` call to allow the MPSSE to stabilize,
             as recommended in FTDI application notes (e.g., AN_135).
        8. Purges (flushes) any existing data in the device's receive and transmit buffers (`FT_Purge`).

        @return True if MPSSE mode was successfully initialized, False otherwise.
        """
        if not self.ftdi_handle:
            logging.error("Cannot initialize MPSSE: Device not open.")
            return False

        try:
            # Reset the device to a known state.
            self.ftdi_handle.resetDevice()
            # Set USB transfer parameters (chunk size for read/write).
            # Larger buffers can improve performance for large data transfers.
            self.ftdi_handle.setUSBParameters(65536, 65536)  # 64KB input/output buffers
            # Disable event/error characters.
            self.ftdi_handle.setChars(0, 0, 0, 0)
            # Set read and write timeouts in milliseconds.
            self.ftdi_handle.setTimeouts(5000, 5000)  # 5 seconds timeout
            # Set the latency timer to 1ms for faster response times in MPSSE mode.
            self.ftdi_handle.setLatencyTimer(1)
            # Disable flow control. MPSSE mode typically doesn't use hardware flow control.
            self.ftdi_handle.setFlowControl(ftd2xx.defines.FLOW_RTS_CTS, 0x00, 0x00)

            # Reset the MPSSE controller by setting bit mode to 0x00 (reset)
            # and then re-enabling MPSSE mode (0x02).
            # AN_135_MPSSE_Basics.2015-08-24.pdf, Page 13/28: Perform a general reset on the MPSSE, not the port itself.
            self.ftdi_handle.setBitMode(0x00, 0x00)  # Reset MPSSE
            # A small delay might be necessary after reset for some devices.
            time.sleep(0.05) # 50ms delay
            # AN_135_MPSSE_Basics.2015-08-24.pdf, Page 13/28: Enable the MPSSE controller. Pin directions are set later through the MPSSE commands.
            self.ftdi_handle.setBitMode(0x00, 0x02)  # Enable MPSSE (0x02 for MPSSE mode)
            time.sleep(0.05) # 50ms delay to allow MPSSE to stabilize

            # Purge (flush) any data in the receive and transmit buffers.
            # This ensures a clean slate before starting new MPSSE operations.
            self.flush_buffer()
            logging.info("MPSSE initialized successfully.")
            return True
        except ftd2xx.ftd2xx.DeviceError as e:
            logging.error(f"Failed to initialize MPSSE: {e}")
            return False

    def close_device(self) -> bool:
        """
        @brief De-initializes and closes the FTDI device.

        This method mirrors the functionality of `ftdi_mpsse_deinit` in the C library.
        It closes the connection to the FTDI device, releasing any resources held by it.

        @return True if the device was successfully closed or was not open, False otherwise.
        """
        if self.ftdi_handle:
            try:
                self.ftdi_handle.close()
                self.ftdi_handle = None  # Clear the handle after closing
                logging.info("Device closed successfully.")
                return True
            except ftd2xx.ftd2xx.DeviceError as e:
                logging.error(f"Failed to close device: {e}")
                return False
        logging.info("Device was not open.")
        return True  # Device was not open, so consider it "closed"

    def flush_buffer(self):
        """
        @brief Clears (purges) the FTDI device's receive and transmit buffers.

        This method mirrors the functionality of `ftdi_mpsse_FlushBuffer` in the C library.
        It is important before starting new communication to ensure no stale
        data is present in the buffers. It uses `purgeBuffer` from the `ftd2xx` library.
        """
        if self.ftdi_handle:
            try:
                # Purge both receive and transmit buffers.
                self.ftdi_handle.purge(ftd2xx.defines.PURGE_RX | ftd2xx.defines.PURGE_TX)
                logging.debug("FTDI device buffers flushed.")
            except ftd2xx.ftd2xx.DeviceError as e:
                logging.error(f"Failed to flush buffers: {e}")
        else:
            logging.warning("Cannot flush buffer: Device not open.")

    def write(self, data: bytes) -> int:
        """
        @brief Writes a sequence of bytes to the FTDI device.

        This method mirrors the functionality of `FT_Write` in the C library.
        It sends the provided byte data to the FTDI device's transmit buffer.

        @param data: The bytes object containing the data to be written.

        @return The number of bytes successfully written, or 0 if an error occurred.
        """
        if self.ftdi_handle:
            try:
                bytes_written = self.ftdi_handle.write(data)
                logging.debug(f"Wrote {bytes_written} bytes to device.")
                return bytes_written
            except ftd2xx.ftd2xx.DeviceError as e:
                logging.error(f"Failed to write data to device: {e}")
                return 0
        logging.error("Cannot write data: Device not open.")
        return 0

    def ReadAllMPSSEBuffer(self) -> bytes:
        """
        @brief Reads all available bytes from the FTDI device's receive buffer.

        This method attempts to read all bytes currently in the FTDI device's receive buffer.

        @return A bytes object containing the read data, or an empty bytes object if an error occurred.
        """
        if self.ftdi_handle:
            try:
                num_bytes = self.ftdi_handle.getQueueStatus()  # Read all
                if num_bytes == 0:
                    return b''
                read_data = self.ftdi_handle.read(num_bytes)
                logging.debug(f"Read {len(read_data)} bytes from device.")
                return read_data
            except ftd2xx.ftd2xx.DeviceError as e:
                logging.error(f"Failed to read data from device: {e}")
                return b''
        logging.error("Cannot read data: Device not open.")
        return b''

    def wait_for_rx_buffer_ready(self, retries: int = 100, delay_us: int = MIN_INTERVAL_US_CHECK_RX_BUFFER) -> bool:
        """
        @brief Waits for the FTDI device's receive buffer to contain data and stabilize.

        This method polls the receive buffer status until data is available or
        the maximum number of retries is reached. It includes a stability check
        to ensure the queue size has stabilized before returning, preventing premature reads.

        @param retries: The maximum number of times to poll the buffer status. Defaults to 100.
        @param delay_us: The delay in microseconds between each poll. Defaults to `MIN_INTERVAL_US_CHECK_RX_BUFFER`.

        @return True if data is available in the receive buffer and stable, False otherwise.
        """
        if not self.ftdi_handle:
            logging.error("Cannot wait for RX buffer: Device not open.")
            return False

        last_queue_size = 0
        stable_count = 0
        for i in range(retries):
            try:
                queue_size = self.ftdi_handle.getQueueStatus()
                if queue_size > 0:
                    # If queue size is stable for a few reads, assume data is ready
                    if queue_size == last_queue_size:
                        stable_count += 1
                    else:
                        stable_count = 0  # Reset if queue size changes
                    last_queue_size = queue_size

                    if stable_count >= MIN_N_TIMES_RX_BUFFER_READY:
                        logging.debug(f"RX buffer ready with {queue_size} bytes after {i + 1} retries.")
                        return True
                else:
                    last_queue_size = 0  # Reset if queue becomes empty
                    stable_count = 0

            except ftd2xx.ftd2xx.DeviceError as e:
                logging.error(f"Failed to get queue status: {e}", exc_info=True)
                return False
            # Convert microseconds to seconds for time.sleep()
            time.sleep(delay_us / 1000000.0)

        logging.warning(f"RX buffer not ready after {retries} retries. Last queue size: {last_queue_size} bytes.")
        return False
