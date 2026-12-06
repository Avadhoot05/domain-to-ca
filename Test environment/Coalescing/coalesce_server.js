// HTTP/2 server for the connection coalescing test (story 7, test D).
// Usage: node coalesce_server.js <cert.pem> <key.pem>
// Logs every TLS connection with its SNI, and every request with the
// connection it arrived on, so a coalesced request shows up as a request for
// bad.thesis.test on the connection opened for ok.thesis.test.

const fs = require("node:fs");
const http2 = require("node:http2");

const [certPath, keyPath] = process.argv.slice(2);
const PORT = 9443;
const PAGE = `<!doctype html>
<p>Page on ok.thesis.test. The frame below loads bad.thesis.test:</p>
<iframe src="https://bad.thesis.test:${PORT}/inner" width="600" height="300"></iframe>
`;

let nextConnection = 0;
const server = http2.createSecureServer({
  cert: fs.readFileSync(certPath),
  key: fs.readFileSync(keyPath),
});

server.on("session", session => {
  session.connectionId = ++nextConnection;
  console.log(
    `connection ${session.connectionId} opened sni=${session.socket.servername}`
  );
});

server.on("stream", (stream, headers) => {
  const authority = headers[":authority"];
  const path = headers[":path"];
  console.log(
    `connection ${stream.session.connectionId} request ${authority}${path}`
  );
  const isPage = path === "/";
  stream.respond({
    ":status": 200,
    "content-type": isPage ? "text/html" : "text/plain",
    "cache-control": "no-store",
  });
  stream.end(isPage ? PAGE : `content from ${authority}\n`);
});

server.listen(PORT, "127.0.0.1", () =>
  console.log(`listening on https://ok.thesis.test:${PORT}/`)
);
