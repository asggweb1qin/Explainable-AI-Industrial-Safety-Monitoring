# Explainable AI-Driven Industrial Safety Monitoring Framework

## Project Information

| Item | Details |
|---|---|
| Student | Khor Yien Qin |
| Institution | Sunway University |
| Programme | Bachelor of Software Engineering |
| Project | Capstone Project II |
| Development Language | Python and C++ |
| Project Type | Artificial Intelligence and IoT Research Prototype |

## Project Overview

The Explainable AI-Driven Industrial Safety Monitoring Framework is an integrated research prototype developed to support environmental monitoring, Personal Protective Equipment (PPE) detection, explainable risk classification and physical warning responses.

The framework combines Internet of Things (IoT) sensing, Computer Vision, Machine Learning, Explainable Artificial Intelligence (XAI) and software engineering principles within a centralised monitoring console.

The system incorporates live environmental observations, automatic helmet detection, bidirectional MQTT communication, historical event management and a separate synthetic risk assessment module.

## Key Features

### Environmental Monitoring

- Temperature monitoring
- Relative humidity monitoring
- Gas-related ADC signal monitoring
- Vibration event detection
- Historical sensor records
- Environmental time-series visualisation
- Telemetry freshness monitoring

### Intelligent PPE Detection

- Fine-tuned YOLO11n object detection
- Helmet compliance detection
- Helmet violation detection
- Confidence-based uncertainty handling
- Class-agnostic Non-Maximum Suppression
- Automatic physical warning responses

### Explainable Risk Assessment

- Random Forest classification
- Low, Medium and High synthetic risk categories
- Configurable safety scenarios
- SHAP feature contribution explanations
- Rule-based safety recommendations

### Physical Warning Mechanism

- Green, yellow and red LED indicators
- Audible buzzer notifications
- OLED environmental and PPE status display
- Automatic PPE warning control
- Controlled sensor validation
- Manual hardware testing
- Command timeout mechanism

### Event Management and Reporting

- Historical event records
- Live and simulated data separation
- Event filtering
- Operator review and acknowledgement
- False positive identification
- Report preparation and export

## System Architecture

Environmental monitoring:

ESP32 Sensors → MQTT Broker → Python Receiver → SQLite → Streamlit Dashboard

PPE monitoring:

Webcam → Fine-tuned YOLO11n → PPE Decision Logic → MQTT → ESP32 → LED, Buzzer and OLED

Synthetic risk assessment:

Scenario Inputs → Random Forest → SHAP Explanation → Safety Recommendations

The synthetic risk assessment workflow is separate from live environmental monitoring and PPE detection.

## Hardware Components

| Component | Purpose |
|---|---|
| ESP32 | Embedded processing and wireless communication |
| DHT22 | Temperature and relative humidity |
| MQ-2 | Relative gas-related analogue signal |
| Vibration Sensor | Binary vibration event detection |
| OLED Display | Local monitoring and warning information |
| Traffic Light Module | Visual warning indicators |
| Buzzer | Audible warning notification |
| Webcam | Computer Vision input |
| Breadboard | Hardware circuit integration |
| Jumper Wires | Electrical connections |

## Software Technologies

- Python 3.11
- C++ and Arduino IDE
- Streamlit
- Ultralytics YOLO11n
- PyTorch
- OpenCV
- Scikit-learn
- SHAP
- Eclipse Mosquitto
- Paho MQTT
- PubSubClient
- SQLite
- NumPy
- pandas
- Matplotlib
- OpenPyXL
- Python-docx
- ReportLab
- Unittest

## Monitoring Console

The application contains six primary functional pages:

1. Operations Centre
2. System Overview
3. Sensor Monitoring
4. PPE Detection
5. Risk Assessment
6. Event History

## Project Structure

```text
Industrial-Safety-Monitoring-Framework/
├── Industrial-Safety-Project/
│   ├── app.py
│   ├── database.py
│   ├── mqtt_receiver.py
│   ├── mqtt_simulator.py
│   ├── ppe_camera.py
│   ├── ppe_warning.py
│   ├── hardware_control.py
│   ├── risk_assessment.py
│   ├── train_risk_model.py
│   ├── prepare_shel5k.py
│   ├── export_reports.py
│   ├── event_review.py
│   ├── review_ui.py
│   ├── history_filters.py
│   ├── presentation_demo.py
│   ├── gas_signal.py
│   ├── ui_style.py
│   ├── requirements.txt
│   ├── helmet.yaml
│   ├── mosquitto_local.conf
│   ├── mosquitto_offline.conf
│   ├── risk_demo_artifacts/
│   ├── runs/
│   └── test scripts
└── Industrial_Safety_PPE_WiFi.ino
```

Additional supporting files are included in the repository.

## Installation Instructions

### Prerequisites

- Windows operating system
- Python 3.11
- Visual Studio Code
- Arduino IDE
- ESP32 board support
- Eclipse Mosquitto MQTT Broker
- USB data cable
- Webcam
- Compatible Wi-Fi network

An NVIDIA GPU is recommended for accelerated model training but is not mandatory for basic CPU-based inference.

### Step 1: Clone the Repository

```powershell
git clone https://github.com/asggweb1qin/Explainable-AI-Industrial-Safety-Monitoring.git
```

Navigate to the application directory:

```powershell
cd Explainable-AI-Industrial-Safety-Monitoring
cd Industrial-Safety-Monitoring-Framework
cd Industrial-Safety-Project
```

Alternatively, download and extract the repository ZIP file.

### Step 2: Create a Python Virtual Environment

```powershell
python -m venv .venv
```

Activate the virtual environment:

```powershell
.\.venv\Scripts\Activate.ps1
```

### Step 3: Install Dependencies

```powershell
python -m pip install -r requirements.txt
```

The dependency list was generated from the development environment. Platform-specific packages and PyTorch CUDA dependencies may require adjustments according to the target computer.

### Step 4: Configure the ESP32 Firmware

Open Industrial_Safety_PPE_WiFi.ino in Arduino IDE.

The sketch should be stored in a folder with the same name as the sketch.

Install the required ESP32 board support and Arduino libraries, including:

- DHT sensor library
- Adafruit GFX Library
- Adafruit SSD1306
- PubSubClient

Configure the following settings locally:

- Wi-Fi SSID
- Wi-Fi password
- MQTT broker IP address

Select the appropriate ESP32 board and COM port, compile the firmware and upload it to the microcontroller.

Private network credentials should not be committed to the repository.

## Running the Framework

Run the following commands from the Industrial-Safety-Project directory in separate terminals.

### Terminal 1: MQTT Broker

```powershell
& "C:\Program Files\mosquitto\mosquitto.exe" -c ".\mosquitto_local.conf" -v
```

Update the broker configuration according to the host computer's current network address.

### Terminal 2: MQTT Receiver

```powershell
python mqtt_receiver.py
```

### Terminal 3: Streamlit Dashboard

```powershell
streamlit run app.py
```

Open the monitoring console at:

http://localhost:8501

Activate the Python virtual environment in each Python terminal before running the application.

## PPE Demonstration

1. Navigate to the PPE Detection page.
2. Select Live Monitoring.
3. Enable the camera.
4. Enable Auto Refresh.
5. Enable automatic PPE hardware warning.
6. Stand at a suitable distance from the webcam.
7. Observe the detection results and physical warning responses.

| Detection State | LED | Buzzer | OLED Status |
|---|---|---|---|
| Helmet compliant | Green | Off | HELMET DETECTED |
| Helmet violation | Red | Brief warning | NO HELMET |
| Uncertain detection | Red | Brief warning | VERIFY HELMET |
| No detection | Yellow | Off | UNKNOWN |

These indicators represent prototype PPE detection states rather than overall workplace safety.

## Machine Learning Models

### Fine-Tuned YOLO11n

Final inference model:

```text
runs/detect/helmet_finetune_v1/weights/best.pt
```

Original trained baseline:

```text
runs/detect/train-3/weights/best.pt
```

### Model Evaluation

| Metric | Original Model | Fine-Tuned Model |
|---|---:|---:|
| Precision | 88.4% | 87.2% |
| Recall | 75.8% | 78.0% |
| mAP50 | 85.6% | 86.2% |
| mAP50–95 | 62.2% | 63.2% |

The results represent dataset validation performance and should not be interpreted as real-world industrial detection accuracy.

### Dataset

The PPE detector was developed using the SHEL5K dataset with converted person-level YOLO annotations.

The selected classes are:

- Class 0: helmet_compliant
- Class 1: helmet_violation

| Partition | Images |
|---|---:|
| Training | 3,983 |
| Validation | 497 |
| Testing | 499 |
| Total | 4,979 |

The full image dataset is not included in this repository. Dataset preparation and inspection scripts are provided.

### Random Forest Model

```text
risk_demo_artifacts/risk_demo_model.joblib
```

Supporting artifacts:

- risk_demo_metrics.json
- risk_demo_confusion_matrix.csv
- synthetic_risk_scenarios.csv

The risk model was trained using synthetic rule-labelled scenarios rather than historical industrial incident records.

## Software Engineering Practices

The project incorporates:

- Iterative and incremental development
- Modular programming
- Separation of concerns
- Requirements engineering
- Configuration management
- Database management
- Defensive programming
- Exception handling
- Corrective maintenance
- User interface design
- Verification and validation
- Regression testing

## Software Testing

The repository includes test scripts covering selected software components and integration workflows.

Example automated test execution:

```powershell
python -m unittest test_ppe_warning -v
```

Hardware-dependent tests require the corresponding physical components and appropriate configuration.

The presence of test scripts does not imply that every test has been independently verified on all computing environments.

## Security and Privacy

The prototype operates within a controlled local network.

Production deployment would require additional security mechanisms, including authenticated MQTT communication, TLS encryption, role-based access control and network segmentation.

Camera observations should be handled according to appropriate privacy requirements.

## Project Limitations

- The MQ-2 signal is not a calibrated gas concentration measurement.
- The vibration sensor detects events rather than vibration amplitude.
- PPE detection performance depends on lighting, visibility and camera positioning.
- Machine learning predictions may contain incorrect or uncertain classifications.
- Risk classifications are derived from synthetic scenarios.
- Historical industrial incident-based prediction remains future work.
- The prototype has not been certified for safety-critical industrial deployment.

## Future Enhancements

- Industrial-grade calibrated sensors
- Multi-camera PPE monitoring
- Multi-zone IoT monitoring
- Historical industrial incident datasets
- Improved model generalisation
- Secure MQTT communication
- Role-based access control
- Centralised industrial monitoring infrastructure
- Advanced explainable decision-support mechanisms

## Academic Disclaimer

This project was developed for academic research, controlled demonstration and evaluation as part of Capstone Project II at Sunway University.

The framework is a research prototype and is not intended to replace certified industrial safety equipment, professional safety assessments or established workplace safety procedures.

## Author

Khor Yien Qin

Bachelor of Software Engineering

Sunway University
