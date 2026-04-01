"""
    MCP Notes and TO-Do mager - server
    protocol : stdio (withour claude)
    transport : json-rpc-2.0 over stdio
    
    mcp -> let my ai model talk to external tool/product/vendor 
    server expose:
    1. Tools -> actions the ai can call (Create note, delete note etc)
    2. Resources -> data ai can read (list all notes)
    3. Prompts -> resuable prompt templates (not used)

stdio:
client write jsonrpc request -> stdin of this server
this server write jsonrpc response -> stdout back. to client
log.debug message-> stderr 
    """
    
    
import json
import sys
import uuid
from datetime import datetime
from typing import Any


notes: dict[str,dict] = {} #{id: {id, title, body, done, created_at}}


def log(msg):
    print(f"[SERVER] {msg}", file=sys.stderr, flush=True) 
    
def send(obj):
    line = json.dumps(obj)
    sys.stdout.write(line + "\n")
    sys.stdout.flush()
    
def ok(request_id, result):
    send({"jsonrpc":"2.0",
          "id":request_id,
          "result":result
          })
    
def err(request_id,code,message):
    send({"jsonrpc":"2.0",
          "id":request_id,
          "error":{"code":code, "message":message}
          })
    
## mcp lifestyle handlers
def handle_initialize(req_id, params):
    client_name = params.get("clientInfo",{}).get("name","unknown")
    log(f"Handshake with client {client_name}")
    
    ok(req_id, {
        "protocolVersion":"2024-12-05",
        "serverInfo": {
            "name":"notes-todo-server",
            "version":"1.0.0",
        },
        "capabilities":{
            "tools": {},
            "resources":{}
        },
    })
    
# tools actions the ai can invoke

TOOLS = [
    {
        "name":"create_note",
        "description":"Create a new note or to-do item",
        "inputSchema":{
            "type":"object",
            "properties":{
                "title": {"type":"string", "description":"Short title for the notes"},
                "body": {"type":"string", "description":"Full/text details"},
            },
            "required":['title']
        },
    },
    {
        "name":"list_notes",
        "description":"List all the notes",
        "inputSchema":{
            "type":"object",
            "properties":{
                "only_pending": {
                    "type":"boolean", "description":"if true, return only incomplete/pending notes"
                },
            },
        },
    },
    {
        "name":"complete_note",
        "description":"Mark a note/ to-do as complete",
        "inputSchema":{
            "type":"object",
            "properties":{
                "id": {"type":"string", "description":"the note ID to mark as done"},
            },
            "required":['id']
        },
    },
    {
        "name":"delete_note",
        "description":"Permanently delete a note by ID",
        "inputSchema":{
            "type":"object",
            "properties":{
                "id": {"type":"string", "description":"the note ID to delete"},
            },
            "required":['id']
        },
    },
    {
        "name":"search_notes",
        "description":"search notes by keyword (title and body)",
        "inputSchema":{
            "type":"object",
            "properties":{
                "query": {"type":"string", "description":"Keyword to search for"},
            },
            "required":['query']
        },
    },
]

def handle_tools_list(req_id):
    ok(req_id, {"tools":TOOLS})
    
def handle_tools_call(req_id, params):
    tool_name = params.get("name")
    args = params.get("arguments", {})
    
    log(f"Tool call -> {tool_name} args ={args}")
    
    #create note
    if tool_name == "create_note":
        note_id = str(uuid.uuid4())[:8]
        note = {
            "id":note_id,
            "title":args['title'],
            "body":args.get("body",""),
            "done":False,
            "created_at":datetime.now().isoformat(),
        }
        notes[note_id] = note
        ok(req_id, {
            "content": [{"type":"text",
                         "text":f"Created note [{note_id}]: {note['title']}"}]
        })
    #list notes
    elif tool_name == "list_notes":
        only_pending = args.get("only_pending", False)
        subset = [n for n in notes.values()
                  if not only_pending or not n['done']]
        
        if not subset:
            text = "No notes found!"
        else:
            lines=[]
            for n in sorted(subset, key=lambda x: x['created_at']):
                status = "[done]" if n["done"] else "[open]"
                body_preview = f"   -> {n['body'][:60]}" if n['body'] else ""
                lines.append(f"{status} [{n['id']}] {n['title']}{body_preview}")
            text = "\n".join(lines)
        ok(req_id, {"content":[{"type":"text", "text":text}]})
    # complete note
    elif tool_name =="complete_note":
        note_id = args.get("id")
        if note_id not in notes:
            ok(req_id, {"content":[{"type":"text",
                                   "text":f"Note [{note_id}] not found"}]})
        else:
            notes[note_id]["done"] = True
            ok(req_id, {"content":[{"type":"text",
                                   "text":f"Marked [{note_id}] as done"}]})
    elif tool_name == "delete_note":
        note_id = args.get("id")
        if note_id not in notes:
            ok(req_id, {"content":[{"type":"text",
                                   "text":f"Note [{note_id}] not found"}]})
        else:
            del notes[note_id]
            # title = notes.pop(note_id)['title']
            ok(req_id, {"content":[{"type":"text",
                                   "text":f"Deleted note [{note_id}]"}]}) 
    elif tool_name == "search_notes":
        query = args.get("query", "").lower()
        hits = [n for n in notes.values()
                if query in n['title'].lower() or query in n['body'].lower()]
        
        if not hits:
            text = f"No notes match {query}"
            
        else:
            lines = [f"Found {len(hits)} matches for {query}"]
            for n in hits:
                status= "[done]" if n["done"] else "[open]"
                lines.append(f"{status} [{n['id']}] {n['title']}")
            text = "\n".join(lines)
        ok(req_id, {
            "content":[{"type":"text", "text":text}]})
    else:
        err(req_id, -32601, f"Unknown tool {tool_name}")
        
        
def handle_resources_list(req_id):
    ok(req_id, {
        "resources":[
            {
                "uri": "notes://all",
                "name":"All notes",
                "description":"All available notes in the system",
                "mimeType": "application/json"
            }
        ]
    })
    
def handle_resources_read(req_id, params):
    uri = params.get("uri")
    if uri == "notes://all":
        snapshot = list(notes.values())
        ok(req_id, {
            "contents":[
                {
                    "uri": "notes://all",
                    "mimeType": "application/json",
                    "text": json.dumps(snapshot, indent=2)
                }
            ]
        })
    else:
        err(req_id, -32602, f"Unknown resource {uri}")
        
        
#main loop - driver
def dispatch(message):
    req_id = message.get("id")
    method = message.get("method","")
    params = message.get("params",{})
    
    log(f"<-------{method}------>")
    
    if method == "initialize":  handle_initialize(req_id, params)
    elif method == "initialized": pass
    elif method == "tools/list": handle_tools_list(req_id)
    elif method == "tools/call": handle_tools_call(req_id, params)
    elif method == "resources/list": handle_resources_list(req_id)
    elif method == "resources/read": handle_resources_read(req_id, params)
    elif method == "ping": ok(req_id, {})
    else:
        log(f"Unknown method : {method}")
        if req_id is not None:
            err(req_id, -32601, f"Method not found: {method}")
    
def main():
    log("NOTES mcp SERVER STARTED - waiting for JSON-RPC message on stdin")
    for raw_line in sys.stdin:
        raw_line = raw_line.strip()
        if not raw_line:
            continue
        try:
            message = json.loads(raw_line)
            dispatch(message)
        except json.JSONDecodeError as e:
            log(f"BAD JSON :{e}")
            send({"jsonrpc":"2.0",
             "id":None,
             "error":{"code":-32700, "message":"Parse error"}})
            
if __name__ == "__main__":
    main()
