import streamlit as st
import pandas as pd
import os
import requests
import logging
import sys
import time
from datetime import datetime, timedelta, timezone
from core.api import session
from core.logger import logger

# --- Global API Counter ---
API_CALL_COUNTER = 0

def _increment_counter(endpoint_name):
    global API_CALL_COUNTER
    API_CALL_COUNTER += 1
    logger.info(f"[bold cyan][API CALL #{API_CALL_COUNTER}][/] Fetching: [green]{endpoint_name}[/]")

# --- Configuration ---
CACHE_CONFIG = {
    'short': 300,
    'medium': 3600,
    'long': 86400
}

THRESHOLDS = {
    'success': 80,
    'utilization': 50,
    'clients': 29,
    'latency': 60,
    'snr': 30,
    'rssi': -65,
    'pkt_loss': 5
}
RESOLUTION_HOURLY = 3600
RESOLUTION_DAILY = 86400

class WirelessAnalyticsLogic:

    def __init__(self):
        self.dashboard = session.get_dashboard()
        self.api_key = os.getenv("MK_CSM_KEY")
        if not self.api_key:
            logger.error("[bold red]MK_CSM_KEY not found in environment variables.[/]")
        self.base_url = "https://api.meraki.com/api/v1"

    # --- Scope Helpers ---
    @st.cache_data(ttl=CACHE_CONFIG['long'])
    def get_organizations(_self):
        _increment_counter("organizations.getOrganizations")
        return _self.dashboard.organizations.getOrganizations()

    @st.cache_data(ttl=CACHE_CONFIG['medium'])
    def get_networks(_self, org_id):
        _increment_counter("organizations.getOrganizationNetworks")
        return _self.dashboard.organizations.getOrganizationNetworks(org_id, productTypes=["wireless"])

    @st.cache_data(ttl=CACHE_CONFIG['short'])
    def get_enabled_ssids(_self, network_id):
        try:
            _increment_counter("wireless.getNetworkWirelessSsids")
            ssids = _self.dashboard.wireless.getNetworkWirelessSsids(network_id)
            return [s for s in ssids if s.get('enabled')]
        except Exception as e:
            logger.error(f"Error fetching SSIDs: {e}")
            return []

    @st.cache_data(ttl=CACHE_CONFIG['medium'])
    def get_ap_tags(_self, org_id, network_id):
        try:
            _increment_counter("organizations.getOrganizationDevices")
            devices = _self.dashboard.organizations.getOrganizationDevices(
                org_id, networkIds=[network_id], productTypes=['wireless']
            )
            tags = set()
            for d in devices:
                tags.update(d.get('tags', []))
            return sorted(list(tags))
        except Exception as e:
            logger.error(f"Error fetching AP tags: {e}")
            return []

    @st.cache_data(ttl=CACHE_CONFIG['medium'])
    def get_network_device_serials(_self, org_id, network_id, ap_tag=None):
        _increment_counter("organizations.getOrganizationDevices (Serials)")
        devices = _self.dashboard.organizations.getOrganizationDevices(
            org_id, networkIds=[network_id], productTypes=['wireless']
        )
        if ap_tag and ap_tag != "All Tags":
            return [d['serial'] for d in devices if ap_tag in d.get('tags', [])]
        return [d['serial'] for d in devices]

    # --- Platform Health ---
    @st.cache_data(ttl=CACHE_CONFIG['short'])
    def fetch_ap_availability(_self, org_id, network_id):
        try:
            _increment_counter("organizations.getOrganizationDevicesAvailabilities")
            statuses = _self.dashboard.organizations.getOrganizationDevicesAvailabilities(
                org_id, networkIds=[network_id], productTypes=['wireless']
            )
            stats = {'total': 0, 'online': 0, 'alerting': 0, 'offline': 0, 'dormant': 0}
            for device in statuses:
                stats['total'] += 1
                status = device.get('status', 'offline')
                if status in stats:
                    stats[status] += 1
            return stats
        except Exception as e:
            logger.error(f"Error fetching AP availability: {e}")
            return {}

    # --- RRM Settings ---
    def _parse_rrm_item(self, item):
        raw_date = item.get('ai', {}).get('lastEnabledAt')
        fmt_date = "N/A"
        if raw_date:
            try:
                dt = datetime.fromisoformat(raw_date.replace('Z', '+00:00'))
                fmt_date = dt.strftime('%b %d, %Y')
            except:
                fmt_date = raw_date

        return {
            'networkId': item.get('networkId'),
            'aiRrmEnabled': item.get('ai', {}).get('enabled', False),
            'aiRrmDate': fmt_date,
            'channelAvoidance': item.get('channel', {}).get('avoidance', {}).get('enabled', False),
            'fraEnabled': item.get('fra', {}).get('enabled', False),
            'busyHourMode': item.get('busyHour', {}).get('schedule', {}).get('mode', 'N/A'),
            'minimizeChanges': item.get('busyHour', {}).get('minimizeChanges', {}).get('enabled', False)
        }

    @st.cache_data(ttl=CACHE_CONFIG['medium'])
    def fetch_rrm_settings(_self, org_id, network_id):
        url = f"{_self.base_url}/organizations/{org_id}/wireless/radio/rrm/byNetwork"
        headers = {"Authorization": f"Bearer {_self.api_key}", "Accept": "application/json"}
        params = {"networkIds[]": [network_id]}
        try:
            _increment_counter("GET /wireless/radio/rrm/byNetwork (Single)")
            response = requests.get(url, headers=headers, params=params)
            response.raise_for_status()
            data = response.json()
            items = data.get('items', []) if isinstance(data, dict) else data
            net_rrm = next((i for i in items if i.get('networkId') == network_id), None)
            if not net_rrm: return {}

            parsed = _self._parse_rrm_item(net_rrm)
            return {
                'aiRrmEnabled': 'Enabled' if parsed['aiRrmEnabled'] else 'Disabled',
                'aiRrmDate': parsed['aiRrmDate'],
                'channelAvoidance': 'Enabled' if parsed['channelAvoidance'] else 'Disabled',
                'fraEnabled': 'Enabled' if parsed['fraEnabled'] else 'Disabled',
                'busyHour': parsed['busyHourMode'],
                'minimizeChanges': 'Enabled' if parsed['minimizeChanges'] else 'Disabled'
            }
        except Exception as e:
            logger.error(f"Error fetching RRM: {e}")
            return {}

    @st.cache_data(ttl=CACHE_CONFIG['medium'])
    def fetch_organization_rrm_settings(_self, org_id):
        url = f"{_self.base_url}/organizations/{org_id}/wireless/radio/rrm/byNetwork"
        headers = {"Authorization": f"Bearer {_self.api_key}", "Accept": "application/json"}
        try:
            _increment_counter("GET /wireless/radio/rrm/byNetwork (Mass)")
            response = requests.get(url, headers=headers)
            response.raise_for_status()
            data = response.json()
            items = data.get('items', []) if isinstance(data, dict) else data
            results = [_self._parse_rrm_item(item) for item in items]
            return pd.DataFrame(results)
        except Exception as e:
            logger.error(f"Error fetching Org RRM: {e}")
            return pd.DataFrame()

    # --- 1. Connection Stats ---
    @st.cache_data(ttl=CACHE_CONFIG['short'])
    def fetch_connection_stats(_self, network_id, t0, t1, band, ssid, ap_tag):
        logger.info(f"Starting Connection Stats Loop for {network_id}...")
        stats = []
        start_dt = datetime.fromisoformat(t0.replace('Z', '+00:00'))
        end_dt = datetime.fromisoformat(t1.replace('Z', '+00:00'))
        current_day = start_dt.replace(hour=0, minute=0, second=0, microsecond=0)

        while current_day < end_dt:
            next_day = current_day + timedelta(days=1)
            t0_str = current_day.isoformat()
            t1_str = next_day.isoformat()
            params = {'networkId': network_id, 't0': t0_str, 't1': t1_str}
            if band: params['band'] = band
            if ssid: params['ssid'] = ssid
            if ap_tag: params['apTag'] = ap_tag

            try:
                _increment_counter(f"wireless.getNetworkWirelessConnectionStats ({t0_str})")
                resp = _self.dashboard.wireless.getNetworkWirelessConnectionStats(**params)
                day_stats = {
                    'startTs': t0_str,
                    'assoc': resp.get('assoc', 0),
                    'auth': resp.get('auth', 0),
                    'dhcp': resp.get('dhcp', 0),
                    'dns': resp.get('dns', 0),
                    'success': resp.get('success', 0)
                }
                stats.append(day_stats)
            except Exception as e:
                stats.append({'startTs': t0_str, 'assoc': 0, 'auth': 0, 'dhcp': 0, 'dns': 0, 'success': 0})

            current_day = next_day
            time.sleep(0.05)
        return stats

    # --- 2. Channel Utilization ---
    @st.cache_data(ttl=CACHE_CONFIG['short'])
    def fetch_channel_utilization(_self, org_id, network_id, t0, t1, serials):
        if not serials: return []
        params = {
            'organizationId': org_id, 'networkIds': [network_id], 'serials': serials,
            't0': t0, 't1': t1, 'interval': RESOLUTION_HOURLY, 'total_pages': 'all'
        }
        processed_data = []
        try:
            _increment_counter("wireless.getOrganizationWirelessDevicesChannelUtilizationHistoryByDeviceByInterval")
            response = _self.dashboard.wireless.getOrganizationWirelessDevicesChannelUtilizationHistoryByDeviceByInterval(**params)
            for item in response:
                serial = item.get('serial')
                start_ts = item.get('startTs')
                for band_data in item.get('byBand', []):
                    total = band_data.get('total', {}).get('percentage')
                    if total is not None:
                        processed_data.append({
                            'startTs': start_ts,
                            'serial': serial,
                            'band': band_data.get('band'),
                            'utilizationTotal': total,
                            'utilizationWiFi': band_data.get('wifi', {}).get('percentage', 0),
                            'utilizationNonWiFi': band_data.get('nonWifi', {}).get('percentage', 0)
                        })
            return processed_data
        except Exception as e:
            logger.error(f"Channel Util Error: {e}")
            return []

    # --- 3. Latency ---
    @st.cache_data(ttl=CACHE_CONFIG['short'])
    def fetch_latency_history_all_categories(_self, network_id, t0, t1, band, ssid, ap_tag):
        categories = [
            ("backgroundTraffic", "Background"),
            ("bestEffortTraffic", "Best Effort"),
            ("videoTraffic", "Video"),
            ("voiceTraffic", "Voice")
        ]
        results = []
        for cat_key, cat_label in categories:
            params = {
                'networkId': network_id, 't0': t0, 't1': t1,
                'resolution': RESOLUTION_DAILY, 'accessCategory': cat_key
            }
            if band: params['band'] = band
            if ssid: params['ssid'] = ssid
            if ap_tag: params['apTag'] = ap_tag
            try:
                _increment_counter(f"wireless.getNetworkWirelessLatencyHistory ({cat_label})")
                data = _self.dashboard.wireless.getNetworkWirelessLatencyHistory(**params)
                for d in data:
                    d['category'] = cat_label
                    results.extend(data)
            except Exception as e:
                logger.error(f"Latency Error ({cat_label}): {e}")
                return results

    # --- 4. Signal Quality ---
    def _fetch_raw_signal_quality_page(self, org_id, network_id, t0, t1, band, ssid, serials):
        url = f"{self.base_url}/organizations/{org_id}/wireless/devices/signalQuality/byDevice"
        headers = {"Authorization": f"Bearer {self.api_key}", "Accept": "application/json"}
        all_data = []
        params = {'networkIds[]': [network_id], 't0': t0, 't1': t1, 'perPage': 1000}
        if band: params['band'] = band
        if ssid: params['ssid'] = ssid
        if serials: params['serials[]'] = serials

        try:
            while url:
                _increment_counter(f"GET signalQuality/byDevice ({t0})")
                resp = requests.get(url, headers=headers, params=params)
                resp.raise_for_status()
                all_data.extend(resp.json())
                links = requests.utils.parse_header_links(resp.headers.get('Link', ''))
                next_link = next((l['url'] for l in links if l['rel'] == 'next'), None)
                url = next_link
                params = None
            return all_data
        except Exception as e:
            logger.error(f"Signal Quality Page Error: {e}")
            return []

    @st.cache_data(ttl=CACHE_CONFIG['short'])
    def fetch_and_process_signal_quality_history(_self, org_id, network_id, t0, t1, band, ssid, serials):
        start_dt = datetime.fromisoformat(t0.replace('Z', '+00:00'))
        end_dt = datetime.fromisoformat(t1.replace('Z', '+00:00'))
        current_day = start_dt.replace(hour=0, minute=0, second=0, microsecond=0)
        aggregated_stats = []
        all_raw_data = []

        while current_day < end_dt:
            next_day = current_day + timedelta(days=1)
            t0_day = current_day.isoformat()
            t1_day = next_day.isoformat()
            daily_raw = _self._fetch_raw_signal_quality_page(org_id, network_id, t0_day, t1_day, band, ssid, serials)

            if daily_raw:
                df_daily = pd.DataFrame(daily_raw)

                if 'device' in df_daily.columns:
                    df_daily['serial'] = df_daily['device'].apply(lambda x: x.get('serial') if isinstance(x, dict) else None)
                    df_daily['name'] = df_daily['device'].apply(lambda x: x.get('name') if isinstance(x, dict) else None)

                df_daily['snr'] = pd.to_numeric(df_daily['snr'], errors='coerce')
                df_daily['rssi'] = pd.to_numeric(df_daily['rssi'], errors='coerce')

                aggregated_stats.append({
                    'startTs': t0_day,
                    'snr': df_daily['snr'].mean(),
                    'rssi': df_daily['rssi'].mean()
                })
                
                all_raw_data.extend(df_daily.to_dict('records'))

            current_day = next_day
            time.sleep(0.1)

        return pd.DataFrame(aggregated_stats), pd.DataFrame(all_raw_data)

    # --- Other Standard Fetchers ---
    @st.cache_data(ttl=CACHE_CONFIG['short'])
    def fetch_client_count_history(_self, network_id, t0, t1, band, ssid, ap_tag):
        params = {'networkId': network_id, 't0': t0, 't1': t1, 'resolution': RESOLUTION_HOURLY}
        if band: params['band'] = band
        if ssid: params['ssid'] = ssid
        if ap_tag: params['apTag'] = ap_tag
        try:
            _increment_counter("wireless.getNetworkWirelessClientCountHistory")
            return _self.dashboard.wireless.getNetworkWirelessClientCountHistory(**params)
        except Exception as e:
            logger.error(f"Client Count Error: {e}")
            return []

    @st.cache_data(ttl=CACHE_CONFIG['short'])
    def fetch_clients_overview(_self, org_id, network_id, serials):
        if not serials: return []
        try:
            _increment_counter("wireless.getOrganizationWirelessClientsOverviewByDevice")
            return _self.dashboard.wireless.getOrganizationWirelessClientsOverviewByDevice(
                org_id, networkIds=[network_id], serials=serials
            )
        except Exception as e:
            logger.error(f"Clients Overview Error: {e}")
            return []

    @st.cache_data(ttl=CACHE_CONFIG['short'])
    def fetch_packet_loss(_self, org_id, network_id, t0, t1, band, ssid, serials):
        params = {'organizationId': org_id, 'networkIds': [network_id], 't0': t0, 't1': t1}
        if band: params['bands'] = [band]
        if ssid: params['ssids'] = [ssid]
        if serials: params['serials'] = serials
        try:
            _increment_counter("wireless.getOrganizationWirelessDevicesPacketLossByDevice")
            return _self.dashboard.wireless.getOrganizationWirelessDevicesPacketLossByDevice(**params)
        except Exception as e:
            logger.error(f"Packet Loss Error: {e}")
            return []

    # --- Processing ---
    def process_active_clients_histogram(self, items):
        counts = []
        ap_details = []
        for item in items:
            count = item.get('counts', {}).get('byStatus', {}).get('online', 0)
            counts.append(count)
            if count > THRESHOLDS['clients']:
                ap_details.append({
                    'Serial': item['serial'],
                    'Name': item.get('name', item['serial']),
                    'Clients': count
                })

        max_val = max(counts) if counts else 0
        limit = max(max_val, THRESHOLDS['clients'])
        bins_data = []
        count_0 = counts.count(0)
        bins_data.append({"range": "0", "sort_key": 0, "ap_count": count_0})

        current_lower = 1
        while current_lower <= limit:
            upper = current_lower + 4
            label = f"{current_lower}-{upper}"
            c = sum(1 for x in counts if current_lower <= x <= upper)
            bins_data.append({"range": label, "sort_key": current_lower, "ap_count": c})
            current_lower += 5

        return pd.DataFrame(bins_data), ap_details

    def process_signal_quality_exceedance(self, df_raw, metric, threshold):
        exceeding = []
        if df_raw.empty: return exceeding

        if metric not in df_raw.columns or 'serial' not in df_raw.columns:
            return exceeding

        df_raw[metric] = pd.to_numeric(df_raw[metric], errors='coerce')
        bad_df = df_raw[df_raw[metric] < threshold].copy()

        if not bad_df.empty:
            agg = bad_df.groupby('serial').agg({metric: 'mean', 'name': 'first'}).reset_index()
            for _, row in agg.iterrows():
                exceeding.append({
                    'Serial': row['serial'],
                    'Name': row.get('name', row['serial']),
                    f'Avg {metric.upper()}': round(row[metric], 2)
                })
        return exceeding