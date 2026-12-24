import streamlit as st
from paho.mqtt import publish


def show_hardware_test():

    with st.sidebar.expander("Hardware Test"):

        st.caption(
            "Manual prototype test only. "
            "Not an AI risk assessment."
        )

        enabled = st.checkbox(
            "Enable hardware testing",
            key="enable_hardware_testing"
        )

        commands = {
            "🟢 Test Green": "g",
            "🟡 Test Yellow": "y",
            "🔴 Test Red + Buzzer": "r",
            "⚫ Turn Off": "o"
        }

        for label, command in commands.items():

            if st.button(
                label,
                key=f"hardware_{command}",
                disabled=not enabled
            ):

                try:
                    publish.single(
                        "industrial/control/test",
                        payload=command,
                        hostname="localhost",
                        port=1883,
                        qos=0,
                        retain=False
                    )

                    st.success(
                        f"Command sent: {command}. "
                        "Check the physical device."
                    )

                except Exception as error:
                    st.error(
                        f"MQTT error: {error}"
                    )