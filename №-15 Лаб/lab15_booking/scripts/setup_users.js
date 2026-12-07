// mongosh -u admin -p --authenticationDatabase admin scripts/setup_users.js
// Пароли замените на свои и НЕ коммитьте.
use lab15_booking
db.createUser({user: "app_user", pwd: "CHANGE_ME", roles: [{role: "readWrite", db: "lab15_booking"}]})
db.createUser({user: "ro_user",  pwd: "CHANGE_ME", roles: [{role: "read",      db: "lab15_booking"}]})
// Тестовой БД lab15_booking_test тоже нужны права для app_user:
db.getSiblingDB("admin").grantRolesToUser("app_user", [{role: "readWrite", db: "lab15_booking_test"}])
