# Roadmap

Target finish: February 8, 2027

## 1. Outline (days 1-2)
- [x] Simulator for one machine with three labeled faults, tests
- [ ] Plots of normal and faulty readings, short design notes

## 2. Simple detector (the baseline)
- [ ] Fixed limits for each sensor
- [ ] Rolling average and z-score detector
- [ ] Evaluation: precision, recall, false alarms per day, time to detect
- [ ] Several machines with different normal levels

## 3. PyTorch model
- [ ] Split data into windows, scale using training data only
- [ ] Small autoencoder and training loop
- [ ] Pick the alert limit on validation data
- [ ] Compare with the baseline on the same test data
- [ ] Tell a failing machine apart from tampered data
- [ ] Test on a public dataset

## 4. Live system
- [ ] Send readings through MQTT
- [ ] Detector service that reads the stream
- [ ] FastAPI endpoints for machine status and alerts
- [ ] Live dashboard
- [ ] Docker Compose to start everything with one command

## 5. Cloud and finish
- [ ] Terraform for AWS, checked with aws-security-scanner
- [ ] Deploy and record a demo (needs my AWS account)
- [ ] Final write-up with results, design choices and limits
