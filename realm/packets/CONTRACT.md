# Engine.IO 4 and Socket.IO 5 text

One WebSocket message holds one packet. Polling joins packets with byte 30.
An empty part, unknown control, extra control data or invalid JSON fails the whole read.
JSON has the depth and Unicode limits of realm/json. Events require a list with a text name first.
As in Socket.IO, that name can't be connect, connect_error, disconnect, disconnecting, newListener or
removeListener, and a connect carries an object. The writer does not check this, so its caller must not
write such an event or connect. Open and refusal carry any JSON. A bare client connect means empty auth.
The writer uses compact JSON, including escaping byte 30.

The clauses cover packet marks, the separator and appending a JSON body.
Parsing, building the event list and joining a batch are checked by examples and replay.
Binary, custom namespaces and acknowledgement IDs are outside the website protocol.
Session direction, payload limits and authentication belong to the caller.
