import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import time
import os
import html
from datetime import datetime, timedelta, timezone
from logic import WirelessAnalyticsLogic, THRESHOLDS, CACHE_CONFIG
from core.logger import logger, ENABLE_FILE_LOGGING, LOG_FILENAME

# --- HELPER FUNCTIONS ---

def get_filter_string(supports_bands=False, supports_tags=False, supports_ssids=False):
    filters = []
    if supports_bands: filters.append("📶 Bands")
    if supports_tags: filters.append("🏷️ AP Tags")
    if supports_ssids: filters.append("🔑 SSIDs")
    return ", ".join(filters) if filters else "No specific filters"

def get_file_content(filename, last_n_lines=None):
    """Safely reads a file. Returns content or error message."""
    if not os.path.exists(filename):
        return f"File not found: {filename}"
    try:
        with open(filename, "r", encoding="utf-8") as f:
            lines = f.readlines()
            if last_n_lines:
                return lines[-last_n_lines:]
            return "".join(lines)
    except Exception as e:
        return f"Error reading file: {e}"

# --- MODAL DIALOGS ---

@st.dialog("System Configuration", width="large")
def show_config_modal():
    st.markdown("### 🛠️ Environment & Logging")
    api_key_status = "✅ Set" if os.getenv("MK_CSM_KEY") else "❌ Missing"
    st.write(f"**API Key (MK_CSM_KEY):** {api_key_status}")
    st.write(f"**Log Level:** `INFO`")
    st.write(f"**File Logging:** `{'Enabled' if ENABLE_FILE_LOGGING else 'Disabled'}`")
    if ENABLE_FILE_LOGGING:
        st.write(f"**Log Filename:** `{LOG_FILENAME}`")
    
    st.divider()
    
    st.markdown("### ⏱️ Caching Timers (Seconds)")
    st.json(CACHE_CONFIG)

    st.markdown("### 📊 Analytics Thresholds")
    st.json(THRESHOLDS)

@st.dialog("Application Logs", width="large")
def show_log_modal():
    st.markdown(f"**Reading from:** `{LOG_FILENAME}`")
    
    # Read last 2000 lines
    lines = get_file_content(LOG_FILENAME, last_n_lines=2000)
    
    if isinstance(lines, list):
        # Create Download Button
        full_content = "".join(lines)
        st.download_button(
            label="📥 Download Log File",
            data=full_content,
            file_name="application_log.txt",
            mime="text/plain"
        )
        
        # --- TERMINAL STYLE RENDERER ---
        # We build an HTML block to simulate a terminal window
        log_html = []
        log_html.append("""
        <style>
            .terminal-window {
                background-color: #0e1117;
                color: #c9d1d9;
                font-family: 'Courier New', Courier, monospace;
                font-size: 12px;
                padding: 15px;
                border-radius: 8px;
                border: 1px solid #30363d;
                height: 500px;
                overflow-y: auto;
                white-space: pre-wrap;
                line-height: 1.4;
            }
            .log-line { margin-bottom: 2px; }
            .log-info { color: #3fb950; }     /* Green */
            .log-warn { color: #d29922; }     /* Orange */
            .log-error { color: #f85149; }    /* Red */
            .log-meta { color: #8b949e; }     /* Grey for timestamps */
        </style>
        <div class="terminal-window">
        """)

        for line in lines:
            safe_line = html.escape(line.strip())
            
            # Determine color class based on content
            css_class = "log-line"
            if "INFO" in safe_line:
                css_class += " log-info"
            elif "WARNING" in safe_line:
                css_class += " log-warn"
            elif "ERROR" in safe_line or "CRITICAL" in safe_line:
                css_class += " log-error"
            
            # Highlight the timestamp (assuming standard format at start)
            # This is a simple heuristic: split by " - " if it exists
            parts = safe_line.split(" - ", 1)
            if len(parts) > 1:
                timestamp = parts[0]
                message = parts[1]
                log_html.append(f'<div class="{css_class}"><span class="log-meta">{timestamp} - </span>{message}</div>')
            else:
                log_html.append(f'<div class="{css_class}">{safe_line}</div>')

        log_html.append("</div>")
        
        # Render the HTML
        st.markdown("".join(log_html), unsafe_allow_html=True)
        
    else:
        st.error(lines)

@st.dialog("License", width="large")
def show_license_modal():
    st.markdown("### Open Source License")
    content = get_file_content("LICENSE")
    st.code(content, language="text")

@st.dialog("ReadMe", width="large")
def show_readme_modal():
    content = get_file_content("README.md")
    st.markdown(content)

# --- MAIN APPLICATION ---

def run_web():
    st.set_page_config(page_title="Meraki Wireless Analytics", layout="wide", initial_sidebar_state="expanded")
    logger.info("[bold green]Initialising Meraki Wireless Analytics Web UI[/]")
    # --- CUSTOM CSS ---
    st.markdown(f"""
    <style>
    :root {{
        --primary-accent: #144a90;
        --top-bar-bg: #07172B;
        --white: #FFFFFF;
        --st-light-grey: rgba(49, 51, 63, 0.6);
        --gradient: linear-gradient(to right, #007bff, #6610f2, #e83e8c, #fd7e14);
    }}

    [data-testid="stIconMaterial"] {{ color: var(--primary-accent) !important; }}
    [data-testid="stBaseButton-header"] {{ color: var(--white) !important; }}
    [data-testid="stMainMenu"] svg {{ fill: var(--white) !important; }}
    .stAppDeployButton {{ display: none !important; }}

    header[data-testid="stHeader"] {{ background-color: transparent; }}
    .top-gradient-bar {{ position: fixed; top: 0; left: 0; width: 100%; height: 4px; background-image: var(--gradient); z-index: 100001; }}
    .top-bar {{ position: fixed; top: 4px; left: 0; width: 100%; height: 56px; background-color: var(--top-bar-bg); z-index: 100000; display: flex; align-items: center; padding-left: 60px; box-shadow: 0 2px 4px rgba(0,0,0,0.2); }}
    .top-bar-text {{ color: var(--white); font-weight: 600; font-size: 1.1em; }}

    .block-container {{ padding-top: 6rem; }}
    </style>
    <div class="top-gradient-bar"></div>
    <div class="top-bar"><div class="top-bar-text">Meraki Wireless Analytics</div></div>
    """, unsafe_allow_html=True)

    try:
        logger.info("[bold blue]Initializing WirelessAnalyticsLogic...[/]")
        logic = WirelessAnalyticsLogic()

        # --- SIDEBAR ---
        with st.sidebar:
            st.header("1. Scope")
            orgs = logic.get_organizations()
            org_map = {o['name']: o['id'] for o in orgs}
            sel_org_name = st.selectbox("Organization", options=sorted(list(org_map.keys())))
            org_id = org_map[sel_org_name]

            networks = logic.get_networks(org_id)
            net_map = {n['name']: n['id'] for n in networks}

            mass_fetch = st.checkbox("Mass Fetch (All Networks)")

            target_nets = []
            if mass_fetch:
                target_nets = networks
                st.info(f"Selected {len(target_nets)} networks.")
            else:
                sel_net_name = st.selectbox("Select Network", options=sorted(list(net_map.keys())))
                target_nets = [next(n for n in networks if n['id'] == net_map[sel_net_name])]

            # --- FILTERS ---
            sel_band, sel_ssid, sel_tag = None, None, None
            if not mass_fetch:
                st.header("2. Filters")
                active_net_id = target_nets[0]['id']
                band_opt = st.selectbox("Band", ["All Bands", "2.4", "5", "6"], index=0)
                sel_band = None if band_opt == "All Bands" else band_opt
                ssids = logic.get_enabled_ssids(active_net_id)
                ssid_map = {s['name']: s['number'] for s in ssids}
                ssid_opt = st.selectbox("SSID", ["All SSIDs"] + list(ssid_map.keys()))
                sel_ssid = ssid_map[ssid_opt] if ssid_opt != "All SSIDs" else None
                ap_tags = logic.get_ap_tags(org_id, active_net_id)
                tag_opt = st.selectbox("AP Tag", ["All Tags"] + ap_tags)
                sel_tag = tag_opt if tag_opt != "All Tags" else None
            else:
                st.warning("Filters are disabled in Mass Fetch mode.")

            st.divider()
            run_btn = st.button("🚀 Refresh Analytics", type="primary", width='stretch')

            # --- ABOUT SECTION ---
            st.divider()
            with st.expander("ℹ️ About", expanded=False):
                st.markdown("### Meraki Wireless Analytics")
                st.caption("Comprehensive health analysis for Cisco Meraki Wireless networks.")
                st.markdown("**Author:** SandroN")
                st.markdown("[GitHub Project Repository](https://github.com/SandroNardi/meraki_wireless_network_analytics)")
                
                st.divider()
                
                if st.button("⚙️ System Configuration", use_container_width=True):
                    show_config_modal()

                if ENABLE_FILE_LOGGING:
                    if st.button("📄 Application Logs", use_container_width=True):
                        show_log_modal()

                c1, c2 = st.columns(2)
                with c1:
                    if st.button("📜 License", use_container_width=True):
                        show_license_modal()
                with c2:
                    if st.button("📖 ReadMe", use_container_width=True):
                        show_readme_modal()

        # --- MAIN CONTENT ---
        if run_btn:
            logger.info(f"[bold green]🚀 Refresh Analytics button clicked.[/] Mode: {'Mass' if mass_fetch else 'Single'}")

            progress_bar = st.progress(0)
            status_text = st.empty()
            total_steps = 1 + (7 * len(target_nets))
            current_step = 0

            def update_progress(message):
                nonlocal current_step
                current_step += 1
                val = min(current_step / total_steps, 1.0)
                progress_bar.progress(val)
                status_text.text(f"Processing: {message}")

            # --- CACHE FIX: Round time to the nearest Hour ---
            now_exact = datetime.now(timezone.utc)
            now_rounded = now_exact.replace(minute=0, second=0, microsecond=0)

            t1 = now_rounded.isoformat()
            t0 = (now_rounded - timedelta(days=7)).isoformat()

            logger.info(f"Time Range (Rounded to Hour for Cache): {t0} to {t1}")

            title_text = f"Analytics for: {target_nets[0]['name']}" if not mass_fetch else f"Mass Analytics ({len(target_nets)} Networks)"
            st.subheader(title_text)

            # --- 1. HEALTH TILES ---
            update_progress("Fetching AP Availability...")
            total_ap_stats = {'total': 0, 'online': 0, 'alerting': 0, 'offline': 0, 'dormant': 0}
            for net in target_nets:
                s = logic.fetch_ap_availability(org_id, net['id'])
                for k in total_ap_stats: total_ap_stats[k] += s.get(k, 0)

            col1, col2 = st.columns([1, 2])
            with col1:
                st.markdown("##### AP Availability")
                c1, c2, c3, c4 = st.columns(4)
                c1.metric("Total", total_ap_stats['total'])
                c2.metric("🟢 Online", total_ap_stats['online'])
                c3.metric("🟡 Alerting", total_ap_stats['alerting'])
                c4.metric("🔴 Offline", total_ap_stats['offline'])

            with col2:
                st.markdown("##### RRM Settings")
                if mass_fetch:
                    df_rrm = logic.fetch_organization_rrm_settings(org_id)
                    if not df_rrm.empty:
                        target_ids = [n['id'] for n in target_nets]
                        df_rrm = df_rrm[df_rrm['networkId'].isin(target_ids)]
                        total_nets = len(df_rrm)
                        ai_count = df_rrm['aiRrmEnabled'].sum()
                        ch_count = df_rrm['channelAvoidance'].sum()
                        fra_count = df_rrm['fraEnabled'].sum()
                        bh_count = df_rrm[df_rrm['busyHourMode'] == 'automatic'].shape[0]

                        r1, r2, r3, r4 = st.columns(4)
                        r1.metric("🧠 AI RRM", f"{ai_count}/{total_nets} Enabled")
                        r2.metric("📶 Ch. Avoidance", f"{ch_count}/{total_nets} Enabled")
                        r3.metric("⏰ Auto BusyHour", f"{bh_count}/{total_nets} Automatic")
                        r4.metric("🔄 FRA", f"{fra_count}/{total_nets} Enabled")

                        with st.expander("View Detailed RRM Settings"):
                            net_name_map = {n['id']: n['name'] for n in target_nets}
                            df_rrm['Network Name'] = df_rrm['networkId'].map(net_name_map)
                            cols = ['Network Name', 'aiRrmEnabled', 'aiRrmDate', 'channelAvoidance', 'fraEnabled', 'busyHourMode']
                            st.dataframe(df_rrm[cols], hide_index=True)
                    else:
                        st.warning("No RRM data found.")
                else:
                    rrm = logic.fetch_rrm_settings(org_id, target_nets[0]['id'])
                    r1, r2, r3, r4 = st.columns(4)
                    r1.metric("🧠 AI RRM", rrm.get('aiRrmEnabled', '-'))
                    r2.metric("📶 Ch. Avoidance", rrm.get('channelAvoidance', '-'))
                    r3.metric("⏰ Busy Hour", rrm.get('busyHour', '-'))
                    r4.metric("🔄 FRA", rrm.get('fraEnabled', '-'))
                    if rrm.get('aiRrmDate') != 'N/A':
                        st.caption(f"📅 AI RRM Enabled: {rrm.get('aiRrmDate')}")

            st.divider()

            # --- 2. GRAPHS AGGREGATION LOOP ---
            agg_cc = []
            agg_clients = []
            agg_conn = []
            agg_util = []
            agg_lat = []
            agg_sig_agg = []
            agg_sig_raw = []

            for net in target_nets:
                nid = net['id']
                nname = net['name']
                serials = logic.get_network_device_serials(org_id, nid, sel_tag)

                update_progress(f"Fetching Client Count ({nname})")
                cc = logic.fetch_client_count_history(nid, t0, t1, sel_band, sel_ssid, sel_tag)
                if cc: agg_cc.extend(cc)

                update_progress(f"Fetching Active Clients ({nname})")
                ac = logic.fetch_clients_overview(org_id, nid, serials)
                if ac and 'items' in ac: agg_clients.extend(ac['items'])

                update_progress(f"Fetching Conn Stats ({nname})")
                cs = logic.fetch_connection_stats(nid, t0, t1, sel_band, sel_ssid, sel_tag)
                if cs: agg_conn.extend(cs)

                update_progress(f"Fetching Channel Util ({nname})")
                cu = logic.fetch_channel_utilization(org_id, nid, t0, t1, serials)
                if cu: agg_util.extend(cu)

                update_progress(f"Fetching Latency ({nname})")
                lat = logic.fetch_latency_history_all_categories(nid, t0, t1, sel_band, sel_ssid, sel_tag)
                if lat: agg_lat.extend(lat)

                update_progress(f"Fetching Signal ({nname})")
                sig_agg, sig_raw = logic.fetch_and_process_signal_quality_history(org_id, nid, t0, t1, sel_band, sel_ssid, serials)
                if not sig_agg.empty: agg_sig_agg.append(sig_agg)
                if not sig_raw.empty: agg_sig_raw.append(sig_raw)

            # --- RENDER GRAPHS ---
            c1, c2 = st.columns(2)
            with c1:
                st.markdown(f"**Wireless Client Count History**")
                f_str = "Mass Analysis (No Filters)" if mass_fetch else get_filter_string(True, True, True)
                st.caption(f"{f_str}")

                df_cc = pd.DataFrame(agg_cc)
                fig_cc = go.Figure()
                if not df_cc.empty:
                    df_cc['startTs'] = pd.to_datetime(df_cc['startTs'])
                    df_cc_agg = df_cc.groupby('startTs')['clientCount'].sum().reset_index()
                    fig_cc.add_trace(go.Scatter(x=df_cc_agg['startTs'], y=df_cc_agg['clientCount'], mode='lines+markers', name='Total Clients', line=dict(color='blue')))
                    fig_cc.update_layout(height=350, template="plotly_white", margin=dict(l=20, r=20, t=20, b=20))
                st.plotly_chart(fig_cc, width='stretch')

            with c2:
                st.markdown(f"**Active Clients per AP**")
                f_str = "Mass Analysis (No Filters)" if mass_fetch else get_filter_string(False, True, False)
                st.caption(f"{f_str} | Threshold: > {THRESHOLDS['clients']} clients")

                hist_data, exceeding_aps = logic.process_active_clients_histogram(agg_clients)
                fig_hist = go.Figure()
                if not hist_data.empty:
                    y_indices = list(range(len(hist_data)))
                    y_labels = hist_data['range'].tolist()
                    x_values = hist_data['ap_count'].tolist()
                    colors = []
                    threshold_bin_index = None
                    for i, row in hist_data.iterrows():
                        label = row['range']
                        idx = y_indices[i]
                        is_danger = False
                        if label != "0" and "-" in label:
                            try:
                                upper = int(label.split('-')[1])
                                if THRESHOLDS['clients'] <= upper:
                                    is_danger = True
                                lower = int(label.split('-')[0])
                                if THRESHOLDS['clients'] >= lower and THRESHOLDS['clients'] <= upper:
                                    threshold_bin_index = idx
                            except: pass
                        colors.append('red' if is_danger else '#144a90')

                    fig_hist.add_trace(go.Bar(y=y_indices, x=x_values, orientation='h', marker_color=colors, text=x_values, textposition='auto'))
                    fig_hist.update_layout(yaxis=dict(tickmode='array', tickvals=y_indices, ticktext=y_labels))
                    if threshold_bin_index is not None:
                        fig_hist.add_shape(type="line", x0=0, x1=1, xref="paper", y0=threshold_bin_index, y1=threshold_bin_index, yref="y", line=dict(color="red", width=3, dash="dot"))
                        fig_hist.add_annotation(x=1, xref="paper", y=threshold_bin_index, yref="y", text=f"Threshold ({THRESHOLDS['clients']})", showarrow=False, yshift=10, font=dict(color="red", size=10))

                    fig_hist.update_layout(height=350, template="plotly_white", margin=dict(l=20, r=20, t=20, b=20), xaxis_title="Number of APs", yaxis_title="Client Count Range")
                st.plotly_chart(fig_hist, width='stretch')
                if exceeding_aps:
                    with st.expander(f"⚠️ {len(exceeding_aps)} APs Exceeding Threshold"):
                        st.dataframe(pd.DataFrame(exceeding_aps), hide_index=True)

            c1, c2 = st.columns(2)
            df_conn = pd.DataFrame(agg_conn)
            with c1:
                st.markdown(f"**Wireless Connection Statistics (Daily)**")
                f_str = "Mass Analysis (No Filters)" if mass_fetch else get_filter_string(True, True, True)
                st.caption(f"{f_str} | Threshold: >{THRESHOLDS['success']}%")

                fig_conn = go.Figure()
                if not df_conn.empty:
                    df_conn['startTs'] = pd.to_datetime(df_conn['startTs'])
                    df_conn_agg = df_conn.groupby('startTs')[['assoc', 'auth', 'dhcp', 'dns', 'success']].sum().reset_index()
                    df_conn_agg['total'] = df_conn_agg[['assoc', 'auth', 'dhcp', 'dns', 'success']].sum(axis=1)
                    df_conn_agg['rate'] = df_conn_agg.apply(lambda x: (x['success']/x['total']*100) if x['total'] > 0 else 0, axis=1)
                    fig_conn.add_trace(go.Scatter(x=df_conn_agg['startTs'], y=df_conn_agg['rate'], name='Avg Success %', line=dict(color='blue')))
                    fig_conn.add_hline(y=THRESHOLDS['success'], line_dash="dot", line_color="red")
                    fig_conn.update_layout(height=350, yaxis_range=[0, 105], template="plotly_white", margin=dict(l=20, r=20, t=20, b=20))
                st.plotly_chart(fig_conn, width='stretch')

            with c2:
                st.markdown(f"**Wireless Connection Failure Step**")
                f_str = "Mass Analysis (No Filters)" if mass_fetch else get_filter_string(True, True, True)
                st.caption(f"{f_str}")

                fig_fail = go.Figure()
                if not df_conn.empty:
                    df_conn_agg = df_conn.groupby('startTs')[['assoc', 'auth', 'dhcp', 'dns', 'success']].sum().reset_index()
                    for step, color in zip(['assoc', 'auth', 'dhcp', 'dns'], ['red', 'orange', 'purple', 'brown']):
                        fig_fail.add_trace(go.Scatter(x=df_conn_agg['startTs'], y=df_conn_agg[step], name=step.title(), line=dict(color=color)))
                    fig_fail.update_layout(height=350, template="plotly_white", margin=dict(l=20, r=20, t=20, b=20))
                st.plotly_chart(fig_fail, width='stretch')

            c1, c2 = st.columns(2)
            with c1:
                st.markdown(f"**Wireless Channel Utilization History**")
                f_str = "Mass Analysis (No Filters)" if mass_fetch else get_filter_string(True, True, False)
                st.caption(f"{f_str} | Threshold: <{THRESHOLDS['utilization']}%")

                df_util = pd.DataFrame(agg_util)
                fig_util = go.Figure()
                if not df_util.empty:
                    df_util['startTs'] = pd.to_datetime(df_util['startTs'])
                    avg_util = df_util.groupby('startTs').agg({
                        'utilizationTotal': 'mean', 'utilizationWiFi': 'mean', 'utilizationNonWiFi': 'mean'
                    }).reset_index()
                    fig_util.add_trace(go.Scatter(x=avg_util['startTs'], y=avg_util['utilizationTotal'], name='Total', line=dict(color='blue')))
                    fig_util.add_trace(go.Scatter(x=avg_util['startTs'], y=avg_util['utilizationWiFi'], name='WiFi', line=dict(color='orange', dash='dot')))
                    fig_util.add_trace(go.Scatter(x=avg_util['startTs'], y=avg_util['utilizationNonWiFi'], name='Non-WiFi', line=dict(color='green', dash='dot')))
                    fig_util.add_hline(y=THRESHOLDS['utilization'], line_dash="dot", line_color="red")
                    fig_util.update_layout(height=350, template="plotly_white", margin=dict(l=20, r=20, t=20, b=20))
                st.plotly_chart(fig_util, width='stretch')

            with c2:
                st.markdown(f"**Wireless Latency History**")
                f_str = "Mass Analysis (No Filters)" if mass_fetch else get_filter_string(True, True, True)
                st.caption(f"{f_str} | Threshold: <{THRESHOLDS['latency']}ms")

                df_lat = pd.DataFrame(agg_lat)
                fig_lat = go.Figure()
                if not df_lat.empty:
                    df_lat['startTs'] = pd.to_datetime(df_lat['startTs'])
                    colors = {'Background': 'blue', 'Best Effort': 'green', 'Video': 'purple', 'Voice': 'orange'}
                    for cat_label in df_lat['category'].unique():
                        cat_df = df_lat[df_lat['category'] == cat_label]
                        cat_agg = cat_df.groupby('startTs')['avgLatencyMs'].mean().reset_index()
                        fig_lat.add_trace(go.Scatter(
                            x=cat_agg['startTs'], y=cat_agg['avgLatencyMs'], name=cat_label, line=dict(color=colors.get(cat_label, 'gray'))
                        ))
                    fig_lat.add_hline(y=THRESHOLDS['latency'], line_dash="dot", line_color="red")
                    fig_lat.update_layout(height=350, template="plotly_white", margin=dict(l=20, r=20, t=20, b=20))
                st.plotly_chart(fig_lat, width='stretch')

            c1, c2 = st.columns(2)
            full_agg_sig = pd.concat(agg_sig_agg) if agg_sig_agg else pd.DataFrame()
            full_raw_sig = pd.concat(agg_sig_raw) if agg_sig_raw else pd.DataFrame()

            with c1:
                st.markdown(f"**Wireless SNR History**")
                f_str = "Mass Analysis (No Filters)" if mass_fetch else get_filter_string(True, True, True)
                st.caption(f"{f_str} | Threshold: >{THRESHOLDS['snr']}dB")

                fig_snr = go.Figure()
                if not full_agg_sig.empty:
                    full_agg_sig['startTs'] = pd.to_datetime(full_agg_sig['startTs'])
                    final_snr = full_agg_sig.groupby('startTs')['snr'].mean().reset_index()
                    fig_snr.add_trace(go.Scatter(x=final_snr['startTs'], y=final_snr['snr'], name='Avg SNR', line=dict(color='darkgreen')))
                    fig_snr.add_hline(y=THRESHOLDS['snr'], line_dash="dot", line_color="red")
                    fig_snr.update_layout(height=350, template="plotly_white", margin=dict(l=20, r=20, t=20, b=20))
                st.plotly_chart(fig_snr, width='stretch')

                bad_snr = logic.process_signal_quality_exceedance(full_raw_sig, 'snr', THRESHOLDS['snr'])
                if bad_snr:
                    with st.expander(f"⚠️ Devices below SNR Threshold ({len(bad_snr)})"):
                        st.dataframe(pd.DataFrame(bad_snr), hide_index=True)

            with c2:
                st.markdown(f"**Wireless RSSI History**")
                f_str = "Mass Analysis (No Filters)" if mass_fetch else get_filter_string(True, True, True)
                st.caption(f"{f_str} | Threshold: >{THRESHOLDS['rssi']}dBm")

                fig_rssi = go.Figure()
                if not full_agg_sig.empty:
                    full_agg_sig['startTs'] = pd.to_datetime(full_agg_sig['startTs'])
                    final_rssi = full_agg_sig.groupby('startTs')['rssi'].mean().reset_index()
                    fig_rssi.add_trace(go.Scatter(x=final_rssi['startTs'], y=final_rssi['rssi'], name='Avg RSSI', line=dict(color='darkblue')))
                    fig_rssi.add_hline(y=THRESHOLDS['rssi'], line_dash="dot", line_color="red")
                    fig_rssi.update_layout(height=350, template="plotly_white", margin=dict(l=20, r=20, t=20, b=20))
                st.plotly_chart(fig_rssi, width='stretch')

                bad_rssi = logic.process_signal_quality_exceedance(full_raw_sig, 'rssi', THRESHOLDS['rssi'])
                if bad_rssi:
                    with st.expander(f"⚠️ Devices below RSSI Threshold ({len(bad_rssi)})"):
                        st.dataframe(pd.DataFrame(bad_rssi), hide_index=True)

            status_text.text("Analysis Complete!")
            progress_bar.progress(1.0)
            time.sleep(0.5)
            status_text.empty()
            progress_bar.empty()
            logger.info("[bold green]Dashboard rendering complete.[/]")

        else:
            logger.info("Waiting for user.")
            st.info("👈 **Please use the sidebar to select your Scope and Filters.**\n\nIf the sidebar is closed, click the **arrow (>>)** in the top-left corner of the screen to open it.")

    except Exception as e:
        logger.error(f"[bold red]Application Error: {e}[/]", exc_info=True)
        st.error(f"Application Error: {e}")

if __name__ == "__main__":
    run_web()