// mongosh-демонстрация (аналог раздела 4 задания). Учебная БД.
use lab15_demo_booking
db.bookings.createIndex({resourceId:1, slotStart:1},
  {unique:true, partialFilterExpression:{status:"active"}})
db.bookings.insertOne({resourceId:"room-01", userId:1001, slotStart:ISODate("2026-03-02T10:00:00Z"), status:"active"})
db.bookings.find({userId:1001})
// Повтор -> ожидается E11000:
db.bookings.insertOne({resourceId:"room-01", userId:1002, slotStart:ISODate("2026-03-02T10:00:00Z"), status:"active"})
db.bookings.updateOne({resourceId:"room-01", slotStart:ISODate("2026-03-02T10:00:00Z")}, {$set:{status:"cancelled"}})
// После отмены слот снова можно занять:
db.bookings.insertOne({resourceId:"room-01", userId:1002, slotStart:ISODate("2026-03-02T10:00:00Z"), status:"active"})
db.bookings.deleteMany({resourceId:"room-01"})
db.bookings.find({userId:1001}).explain("executionStats")
