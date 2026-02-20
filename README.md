# Meraki Wireless Analytics 📡

A comprehensive, interactive dashboard for analyzing the health, performance, and configuration of Cisco Meraki Wireless networks. Built with **Streamlit**, **Plotly**, and the **Meraki Dashboard API**, this tool provides both deep-dive analysis for single networks and high-level summaries for entire organizations.

---

## 📂 Project Structure

```text
wireless_network_analytics/
├── .streamlit/
│   └── config.toml       # Streamlit theme and server configuration
├── core/
│   ├── __init__.py
│   ├── api.py            # Singleton session management for Meraki SDK
│   └── logger.py         # Rich logging configuration (Console + File)
├── logic.py              # Backend logic, API calls, caching, and data processing
├── web.py                # Frontend UI, layout, and visualization
├── application.log       # Runtime logs (auto-generated)
├── requirements.txt      # Python dependencies
├── LICENSE               # MIT License file
└── README.md             # Project documentation
```

---

## ✨ Key Features

*   **Dual Operation Modes**:
    *   **Single Network**: Deep dive with filtering by Band (2.4/5/6GHz), SSID, and AP Tags.
    *   **Mass Fetch**: Aggregated view of all networks in an organization (Filters disabled for performance).
*   **Health Tiles**: Real-time AP status (Online/Alerting/Offline) and RRM Configuration auditing.
*   **Interactive Visualizations**:
    *   Client Count History.
    *   Active Clients per AP (Histogram with threshold indicators).
    *   Connection Success Rates & Failure Steps (Assoc, Auth, DHCP, DNS).
    *   Channel Utilization (Total, WiFi, Non-WiFi).
    *   Latency History (Split by Access Category: Voice, Video, Best Effort).
    *   Signal Quality (SNR & RSSI) with outlier detection.
*   **Smart Caching**: Optimized API usage with configurable short, medium, and long-term caching.
*   **Advanced Logging**: Color-coded console output (via `Rich`) and persistent file logging with a built-in log viewer in the UI.

---

## 🚀 Getting Started

### 1. Prerequisites
*   Python 3.9 or higher.
*   A Cisco Meraki API Key.

### 2. Installation
Clone the repository and install the required dependencies:

```bash
pip install streamlit pandas plotly meraki requests rich
```

### 3. Environment Configuration
The application requires your Meraki API key to be set as an environment variable for security.

*   **Windows (PowerShell)**:
    ```powershell
    $env:MK_CSM_KEY = "your_api_key_here"
    ```
*   **Mac/Linux**:
    ```bash
    export MK_CSM_KEY="your_api_key_here"
    ```

### 4. Launching the App
Run the application using Streamlit:

```bash
streamlit run web.py
```

---

## ⚙️ Customization & Configuration

You can adjust system behavior by modifying constants in `logic.py` and `core/logger.py`.

### Analytics Thresholds (`logic.py`)
These values determine where red threshold lines appear on graphs and which devices are flagged in alert lists or warning tables.

```python
THRESHOLDS = {
    'success': 80,       # Target Success Rate (%)
    'utilization': 50,   # Max Channel Utilization (%)
    'clients': 29,       # Max Clients per AP
    'latency': 60,       # Max Latency (ms)
    'snr': 30,           # Min SNR (dB)
    'rssi': -65,         # Min RSSI (dBm)
    'pkt_loss': 5        # Max Packet Loss (%)
}
```

#### How thresholds are visualized

- **Red reference lines on charts**:
  - **Success rate**: A red dotted line at `THRESHOLDS['success']` on the *Wireless Connection Statistics* chart.
  - **Utilization**: A red dotted line at `THRESHOLDS['utilization']` on the *Wireless Channel Utilization History* chart.
  - **Latency**: A red dotted line at `THRESHOLDS['latency']` on the *Wireless Latency History* chart.
  - **SNR / RSSI**: Red dotted lines at `THRESHOLDS['snr']` and `THRESHOLDS['rssi']` on the respective *Signal Quality* charts.

- **Color‑coded histogram bins**:
  - In *Active Clients per AP*, client-count ranges that reach or exceed `THRESHOLDS['clients']` are drawn in **red**, and the bin that contains the exact threshold is annotated with a **“Threshold (…)”** label.

#### Devices exceeding thresholds

- **APs with too many clients**:
  - Any AP whose online client count is **greater than** `THRESHOLDS['clients']` is collected into an alert list.
  - These APs are shown in an expandable section labeled **“⚠️ n APs Exceeding Threshold”**, with a table containing **Serial**, **Name**, and **Clients**.

- **Devices with poor SNR / RSSI**:
  - Any device whose average **SNR** is **below** `THRESHOLDS['snr']` or whose average **RSSI** is **below** `THRESHOLDS['rssi']` is considered to be exceeding the (minimum) quality threshold.
  - These devices appear in separate expandable sections:
    - **“⚠️ Devices below SNR Threshold (n)”**
    - **“⚠️ Devices below RSSI Threshold (n)”**
  - Each table lists **Serial**, **Name**, and the averaged metric (e.g., **Avg SNR**, **Avg RSSI**) so you can quickly identify which radios are driving the red portions of the charts.

Together, the red lines, colored bars, and expandable tables give you both an at‑a‑glance view of threshold breaches and a detailed list of the specific devices involved.

### Caching Timers (`logic.py`)
Control how long data is stored in memory to reduce API calls.
*   **Short (300s)**: Real-time metrics (Client counts, Connection stats).
*   **Medium (3600s)**: Device lists, RRM settings.
*   **Long (86400s)**: Organization structure.

### Logging (`core/logger.py`)
*   **ENABLE_FILE_LOGGING**: Set to `True` to write logs to `application.log`.
*   **Console Output**: Always enabled using `Rich` for color-coded output.

---

## ⚠️ API Usage & Limitations

This application strictly adheres to Meraki API rate limits (429 handling) and uses an "API Economy" approach.

### Beta & Direct API Calls
While most data is fetched via the official Meraki Python SDK, specific endpoints use direct HTTP requests because they are in **Beta** or require specific handling:

1.  **Signal Quality**: `GET /organizations/{orgId}/wireless/devices/signalQuality/byDevice`
    *   *Note*: This is a Beta endpoint used to fetch SNR and RSSI history.
2.  **RRM Settings**: `GET /organizations/{orgId}/wireless/radio/rrm/byNetwork`
    *   *Note*: Used to fetch RF profiles and AI-RRM configurations.

### Filtering Limitations
*   **Single Network Mode**: Full filtering available (Band, SSID, AP Tag).
*   **Mass Fetch Mode**: **Filters are disabled.** This is a design choice to prevent API exhaustion when aggregating data across potentially hundreds of networks.

---

## 📝 License

This project is licensed under the **MIT License**. See the LICENSE file for details.

**Author**: SandroN

---

## 🔌 Meraki API Calls Reference

This application uses the following Meraki Dashboard API endpoints. Each API call is documented with a link to the official Meraki API documentation.

### Organizations

- **getOrganizations**
  - Documentation: https://developer.cisco.com/meraki/api-v1/#!get-organization
  - Used in: `get_organizations()`

- **getOrganizationNetworks**
  - Documentation: https://developer.cisco.com/meraki/api-v1/#!get-organization-networks
  - Used in: `get_networks()`

- **getOrganizationDevices**
  - Documentation: https://developer.cisco.com/meraki/api-v1/#!get-organization-devices
  - Used in: `get_ap_tags()`, `get_network_device_serials()`

- **getOrganizationDevicesAvailabilities**
  - Documentation: https://developer.cisco.com/meraki/api-v1/#!get-organization-device-availabilities
  - Used in: `fetch_ap_availability()`

### Wireless

- **getNetworkWirelessSsids**
  - Documentation: https://developer.cisco.com/meraki/api-v1/#!get-network-wireless-ssids
  - Used in: `get_enabled_ssids()`

- **getNetworkWirelessConnectionStats**
  - Documentation: https://developer.cisco.com/meraki/api-v1/#!get-network-wireless-connection-stats
  - Used in: `fetch_connection_stats()`

- **getNetworkWirelessClientCountHistory**
  - Documentation: https://developer.cisco.com/meraki/api-v1/#!get-network-wireless-client-count-history
  - Used in: `fetch_client_count_history()`

- **getNetworkWirelessLatencyHistory**
  - Documentation: https://developer.cisco.com/meraki/api-v1/#!get-network-wireless-latency-history
  - Used in: `fetch_latency_history_all_categories()`

- **getOrganizationWirelessDevicesChannelUtilizationHistoryByDeviceByInterval**
  - Documentation: https://developer.cisco.com/meraki/api-v1/#!get-organization-wireless-devices-channel-utilization-history-by-device-by-interval
  - Used in: `fetch_channel_utilization()`

- **getOrganizationWirelessClientsOverviewByDevice**
  - Documentation: https://developer.cisco.com/meraki/api-v1/#!get-organization-wireless-clients-overview-by-device
  - Used in: `fetch_clients_overview()`

- **getOrganizationWirelessDevicesPacketLossByDevice**
  - Documentation: https://developer.cisco.com/meraki/api-v1/#!get-organization-wireless-devices-packet-loss-by-device
  - Used in: `fetch_packet_loss()`

### Custom REST Endpoints

- **GET /organizations/{orgId}/wireless/radio/rrm/byNetwork**
  - Documentation: https://developer.cisco.com/meraki/api-v1/#!get-organization-wireless-radio-rrm-by-network
  - Used in: `fetch_rrm_settings()`, `fetch_organization_rrm_settings()`

- **GET /organizations/{orgId}/wireless/devices/signalQuality/byDevice**
  - Documentation: https://developer.cisco.com/meraki/api-v1/#!get-organization-wireless-devices-signal-quality-by-device
  - Used in: `_fetch_raw_signal_quality_page()`
For complete Meraki API documentation, visit: https://developer.cisco.com/meraki/api-v1/

