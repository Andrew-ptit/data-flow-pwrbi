# Plan — feature 006

1. **Kiến trúc**: một module thuần `sources/assistant_data_profile.py` tính `dataProfile` từ các bảng đã bind; `AssistantSessionStore.understand()` gọi nó dưới cùng khoá với `modelView` và trả kèm trong phản hồi `understand`/`state`; task pane mang `dataProfile` trong `state.flow` và `assistant_understand.js` vẽ khối "Chất lượng dữ liệu". Không đụng engine WL2, không đổi hash.
2. **Giữ số đo toàn bộ** (DQ06): hồ sơ được tính trước tìm khoá; khi tìm khoá ném giới hạn, store giữ bản hồ sơ và gắn lại cho lần đo mẫu kế tiếp nếu chữ ký bảng khớp.
3. **Thứ tự**: 006A (T600–T608) → 006A2 (T610–T614) → 006B (T620–T626). Mỗi đợt kết thúc bằng hồi quy trên commit cuối.
4. **Rủi ro**: test ghim tập khoá đóng của phản hồi (liệt kê ở T600); kích thước phản hồi (hồ sơ nhỏ: mỗi cột một object, `top` tối đa 5); hiệu năng (một lượt duyệt mỗi ô, trần 400.000 ô).
5. **Kiểm chứng**: oracle viết tay trong tasks.md; flow tester nhóm I; fast gate; task-pane gate. Excel thật ghi riêng.
