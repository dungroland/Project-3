# Dữ liệu

| Profile | Nút quang / router | Sợi vật lý / cung sợi | Cạnh IP / cung IP | Slot | C_eff | Demand |
|---|---:|---:|---:|---:|---:|---|
| Paper SA | 10 / 6 | 14 / 28 | 8 / 16 | 70 | 80 Gbps | 10–100 Gbps |
| Paper DRL | 40 / 20 | 80 / 160 | 50 / 100 | 70 | 64 Gbps | 20–100 Gbps |

Paper SA và Paper DRL dùng topology tái dựng. Mỗi cặp trong bảng sinh hai cung. Seed topology lần lượt là 17 và 41. Giá trị 70 slot trong profile DRL là lựa chọn triển khai. Hai topology được dựng trong services/datasets.py và lưu ở data/topologies/.

Demand được sinh ngẫu nhiên theo seed bằng traffic.py khi chạy thực nghiệm, nên không cần lưu tệp demand.
