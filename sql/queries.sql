-- name: equipment_list
-- 1. SELECT: каталог оборудования.
SELECT id, name, hourly_rate, is_working FROM equipment ORDER BY name, id;

-- name: users_list
-- 2. SELECT: пользователи сервиса (раздел статистики).
SELECT id, name, email, is_active FROM users ORDER BY name, id;

-- name: equipment_search
-- 3. WHERE: поиск по названию и верхней границе тарифа.
SELECT id, name, hourly_rate, is_working FROM equipment
WHERE instr(lower(name), lower(?)) > 0
AND CAST(hourly_rate AS REAL) <= ? ORDER BY name, id;

-- name: equipment_detail
-- 4. WHERE: отдельная единица техники.
SELECT id, name, hourly_rate, is_working FROM equipment WHERE id = ?;

-- name: available_equipment
-- 5. WHERE: исправная техника без пересечений в полуоткрытом интервале.
SELECT e.id, e.name, e.hourly_rate, e.is_working FROM equipment AS e
WHERE e.is_working = 1 AND NOT EXISTS (
    SELECT 1 FROM bookings AS b WHERE b.equipment_id = e.id
    AND b.is_cancelled = 0 AND b.start < ? AND b.end > ?
) ORDER BY e.name, e.id;

-- name: bookings_list
-- 6. JOIN: история бронирований с именами пользователей и техники.
SELECT b.*, u.name AS user_name, u.email AS user_email,
       e.name AS equipment_name FROM bookings AS b
JOIN users AS u ON u.id = b.user_id
JOIN equipment AS e ON e.id = b.equipment_id ORDER BY b.start, b.id;

-- name: active_bookings
-- 7. JOIN + WHERE: подтвержденные (не отмененные) бронирования.
SELECT b.*, u.name AS user_name, u.email AS user_email,
       e.name AS equipment_name FROM bookings AS b
JOIN users AS u ON u.id = b.user_id
JOIN equipment AS e ON e.id = b.equipment_id
WHERE b.is_cancelled = 0 ORDER BY b.start, b.id;

-- name: booking_detail
-- 8. JOIN + WHERE: карточка бронирования со связанными данными.
SELECT b.*, u.name AS user_name, u.email AS user_email,
       e.name AS equipment_name FROM bookings AS b
JOIN users AS u ON u.id = b.user_id
JOIN equipment AS e ON e.id = b.equipment_id WHERE b.id = ?;

-- name: booking_totals
-- 9. Агрегаты COUNT и SUM: общее количество, подтвержденные и отмененные.
SELECT COUNT(*) AS total,
       COALESCE(SUM(is_cancelled = 0), 0) AS active,
       COALESCE(SUM(is_cancelled = 1), 0) AS cancelled FROM bookings;

-- name: equipment_totals
-- 10. Агрегаты COUNT и SUM: размер каталога и число исправных устройств.
SELECT COUNT(*) AS total, COALESCE(SUM(is_working), 0) AS working
FROM equipment;

-- name: equipment_statistics
-- 11. GROUP BY + LEFT JOIN: число подтвержденных броней, включая нули.
SELECT e.id, e.name, COUNT(b.id) AS bookings_count FROM equipment AS e
LEFT JOIN bookings AS b ON b.equipment_id = e.id AND b.is_cancelled = 0
GROUP BY e.id, e.name ORDER BY bookings_count DESC, e.id;

-- name: user_statistics
-- 12. GROUP BY + LEFT JOIN: количество броней каждого пользователя.
SELECT u.id, u.name, COUNT(b.id) AS bookings_count FROM users AS u
LEFT JOIN bookings AS b ON b.user_id = u.id AND b.is_cancelled = 0
GROUP BY u.id, u.name ORDER BY bookings_count DESC, u.id;

-- name: popular_equipment
-- 13. GROUP BY + HAVING: техника, превышающая заданное число броней.
SELECT e.id, e.name, COUNT(b.id) AS bookings_count FROM equipment AS e
LEFT JOIN bookings AS b ON b.equipment_id = e.id AND b.is_cancelled = 0
GROUP BY e.id, e.name HAVING COUNT(b.id) > ?
ORDER BY bookings_count DESC, e.id;
