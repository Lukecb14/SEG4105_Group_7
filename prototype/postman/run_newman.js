// Runs the Postman collection with Newman against a running API.
// Install Newman once:  npm install --prefix postman newman
// Start the API, then:  node postman/run_newman.js [baseUrl]
// The collection's delivery-confirmation request asks the user to pick a photo;
// this runner supplies postman/sample-delivery.jpg instead, without editing the collection.
const path = require("path");
const newman = require("newman");

const collection = require("./Shipping_Management_API.postman_collection.json");
const photo = path.join(__dirname, "sample-delivery.jpg");

function attachPhoto(items) {
  for (const item of items) {
    if (item.item) attachPhoto(item.item);
    const form = item.request && item.request.body && item.request.body.formdata;
    if (form) form.filter((f) => f.type === "file").forEach((f) => { f.src = photo; });
  }
}
attachPhoto(collection.item);

newman.run(
  {
    collection,
    envVar: [{ key: "baseUrl", value: process.argv[2] || "http://127.0.0.1:8000" }],
    reporters: ["cli"],
  },
  (err, summary) => {
    if (err) throw err;
    process.exitCode = summary.run.failures.length ? 1 : 0;
  }
);
