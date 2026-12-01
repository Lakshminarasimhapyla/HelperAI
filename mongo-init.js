const appUsername = process.env.MONGO_APP_USERNAME || "helperai";
const appPassword = process.env.MONGO_APP_PASSWORD;

if (!appPassword) {
  quit(1);
}

const database = db.getSiblingDB("helperai");

database.createUser({
  user: appUsername,
  pwd: appPassword,
  roles: [
    {
      role: "readWrite",
      db: "helperai"
    }
  ]
});
