# References

Each entry was checked on 2026-12-04 against the publisher's or an indexing service's record (DOI,
venue, volume and pages). Short keys are used in `methodology.md` and the presentation.

**[Neto2023]** E. C. P. Neto, S. Dadkhah, R. Ferreira, A. Zohourian, R. Lu, A. A. Ghorbani.
"CICIoT2023: A Real-Time Dataset and Benchmark for Large-Scale Attacks in IoT Environment."
*Sensors* 23(13):5941, 2023. DOI [10.3390/s23135941](https://doi.org/10.3390/s23135941).
Dataset: Canadian Institute for Cybersecurity, University of New Brunswick,
<https://www.unb.ca/cic/datasets/iotdataset-2023.html>.

**[Liu2008]** F. T. Liu, K. M. Ting, Z.-H. Zhou. "Isolation Forest." *Proc. 8th IEEE International
Conference on Data Mining (ICDM 2008)*, pp. 413–422, 2008. DOI
[10.1109/ICDM.2008.17](https://doi.org/10.1109/ICDM.2008.17).

**[Breiman2001]** L. Breiman. "Random Forests." *Machine Learning* 45(1):5–32, 2001. DOI
[10.1023/A:1010933404324](https://doi.org/10.1023/A:1010933404324).

**[Chen2016]** T. Chen, C. Guestrin. "XGBoost: A Scalable Tree Boosting System." *Proc. 22nd ACM
SIGKDD International Conference on Knowledge Discovery and Data Mining (KDD '16)*, 2016. DOI
[10.1145/2939672.2939785](https://doi.org/10.1145/2939672.2939785).

**[Pedregosa2011]** F. Pedregosa et al. "Scikit-learn: Machine Learning in Python." *Journal of
Machine Learning Research* 12:2825–2830, 2011. <https://jmlr.org/papers/v12/pedregosa11a.html>.

**[Chandola2009]** V. Chandola, A. Banerjee, V. Kumar. "Anomaly Detection: A Survey." *ACM
Computing Surveys* 41(3), article 15, 2009. DOI [10.1145/1541880.1541882](https://doi.org/10.1145/1541880.1541882).

**[Sommer2010]** R. Sommer, V. Paxson. "Outside the Closed World: On Using Machine Learning for
Network Intrusion Detection." *Proc. IEEE Symposium on Security and Privacy*, pp. 305–316, 2010.
DOI [10.1109/SP.2010.25](https://doi.org/10.1109/SP.2010.25).

**[Arp2022]** D. Arp, E. Quiring, F. Pendlebury, A. Warnecke, F. Pierazzi, C. Wressnegger,
L. Cavallaro, K. Rieck. "Dos and Don'ts of Machine Learning in Computer Security." *Proc. 31st
USENIX Security Symposium*, pp. 3971–3988, 2022.
<https://www.usenix.org/conference/usenixsecurity22/presentation/arp> (preprint arXiv:2010.09470).

**[Hindy2021]** H. Hindy, E. Bayne, M. Bures, R. Atkinson, C. Tachtatzis, X. Bellekens. "Machine
Learning Based IoT Intrusion Detection System: An MQTT Case Study (MQTT-IoT-IDS2020 Dataset)."
In *Selected Papers from the 12th International Networking Conference (INC 2020)*, Lecture Notes in
Networks and Systems 180, pp. 73–84, Springer, 2021. DOI
[10.1007/978-3-030-64758-2_6](https://doi.org/10.1007/978-3-030-64758-2_6) (preprint arXiv:2006.15340).

**[Vaccari2020]** I. Vaccari, G. Chiola, M. Aiello, M. Mongelli, E. Cambiaso. "MQTTset, a New
Dataset for Machine Learning Techniques on MQTT." *Sensors* 20(22):6578, 2020. DOI
[10.3390/s20226578](https://doi.org/10.3390/s20226578).

**[Kolias2017]** C. Kolias, G. Kambourakis, A. Stavrou, J. Voas. "DDoS in the IoT: Mirai and Other
Botnets." *Computer* 50(7):80–84, 2017. DOI [10.1109/MC.2017.201](https://doi.org/10.1109/MC.2017.201).

**[MQTT311]** A. Banks, R. Gupta (eds.). *MQTT Version 3.1.1.* OASIS Standard, 29 October 2014.
<https://docs.oasis-open.org/mqtt/mqtt/v3.1.1/os/mqtt-v3.1.1-os.html>.

## Software

Mosquitto 2.0.22 (Eclipse), paho-mqtt 2 (Eclipse), PubSubClient 2.8 (N. O'Leary), ArduinoJson 7,
Adafruit DHT sensor library, Arduino-ESP32 core 3.3.8 (Espressif), Streamlit, Plotly, pandas,
NumPy, scikit-learn 1.9, XGBoost 3.4 — exact versions of the Python environment are logged in
`results/offline/final/run_info.json` and the model cards.
