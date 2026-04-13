import socketio
import base64
import hashlib
import time
from datetime import datetime
from aiohttp import web
from Crypto.Cipher import AES


from kyber_py.ml_kem import ML_KEM_768
from dilithium_py.ml_dsa import ML_DSA_44

sio = socketio.AsyncServer(cors_allowed_origins="*")
app = web.Application()
sio.attach(app)

# ---------------- DATA STORAGE (SECURE REGISTRY) ----------------
users = {}
message_history = {}

# ---------------- SECURITY LOGGING (AUDIT TRAIL) ----------------
def security_log(event, status, user="SYSTEM", alert=None):
    ts = datetime.now().strftime("%H:%M:%S.%f")
    print(f"\n[🛡️ Q-SHIELD AUDIT] [{ts}]")
    print(f"EVENT  : {event}")
    print(f"NODE   : {user}")
    print(f"STATUS : {status}")
    if alert:
        print(f"⚠️ ALERT: {alert}")
    print("-------------------------------------------")


def is_replay_attack(sender, timestamp):
    if sender not in message_history:
        message_history[sender] = []
    if timestamp in message_history[sender]:
        return True
    
    message_history[sender].append(timestamp)
    if len(message_history[sender]) > 100:
        message_history[sender].pop(0)
    return False


@sio.event
async def connect(sid, environ):
    print(f"⚡ SECURE_SYNC: Node connected [{sid}]")

@sio.event
async def register(sid, data):
    username = data.get("username")
    if not username: return

    
    print(f"⏳ Generating REAL Lattice PQC Keys for '{username}'... (Pure Python takes a moment)")
    
    kyber_pk, kyber_sk = ML_KEM_768.keygen()
    dil_pk, dil_sk = ML_DSA_44.keygen()

    users[username] = {
        "sid": sid,
        "kyber_pk": kyber_pk,
        "kyber_sk": kyber_sk,
        "dil_pk": dil_pk,
        "dil_sk": dil_sk,
        "registered_at": time.time()
    }

    security_log("NODE_ACTIVATION", "SUCCESS", username)
    await sio.emit("updateUserList", list(users.keys()))

# ---------------- SEND MESSAGE (MODULE 2: REAL PQC CORE) ----------------
@sio.event
async def send_secure_message(sid, data):
    sender = data.get("from")
    receiver = data.get("to")
    raw_message = data.get("message")
    timestamp = data.get("timestamp")

    if receiver not in users or sender not in users:
        return

    if is_replay_attack(sender, timestamp):
        security_log("SECURITY_VIOLATION", "BLOCKED", sender, "Replay Attack Detected")
        return

    # --- LAYER 1: KYBER ENCAPSULATION (Real Quantum Tunnel) ---
    receiver_kyber_pk = users[receiver]["kyber_pk"]
    
    # Encapsulating the shared secret using the Receiver's Public Kyber Key
    shared_secret, kyber_cipher = ML_KEM_768.encaps(receiver_kyber_pk)

    # --- LAYER 2: AES-256-GCM CLASSICAL SHIELD ---
    # We use the Quantum Shared Secret as our AES Key
    aes_key = hashlib.sha3_512(shared_secret).digest()[:32]
    cipher = AES.new(aes_key, AES.MODE_GCM)
    ciphertext, tag = cipher.encrypt_and_digest(raw_message.encode())

    # --- LAYER 3: DILITHIUM DIGITAL SEAL (Real Signature) ---
    sender_dil_sk = users[sender]["dil_sk"]
    
    # The signature is mathematically generated from the ciphertext using Dilithium-44
    signature = ML_DSA_44.sign(sender_dil_sk, ciphertext)

    # ---------------- MITM SIMULATION & AUTO-SCAN ----------------
    transmission_ciphertext = ciphertext
    is_attack = "attack" in raw_message.lower()

    if is_attack:
        # HACKER FLIPS A BYTE: Simulating a Real-World MITM Attack
        transmission_ciphertext = ciphertext[:-1] + bytes([ciphertext[-1] ^ 1])
    
    # ---------------- LAYER 4: REAL DILITHIUM VERIFICATION ----------------
    sender_dil_pk = users[sender]["dil_pk"]
    is_valid = True

    try:
        # REAL LOGIC: This will mathematically fail if the ciphertext was tampered!
        is_valid = ML_DSA_44.verify(sender_dil_pk, transmission_ciphertext, signature)
    except Exception:
        is_valid = False

    if not is_valid:
        security_log("CRYPTOGRAPHIC_FAILURE", "CRITICAL", sender, "Dilithium-44 Signature Mismatch!")
        print(f"🛡️ [AUTO-SCAN]: MITM Bit-Flipping detected! Packet mathematically invalid. Destroyed.")
        return # TERMINATE PACKET - IT WILL NEVER REACH THE RECEIVER

    # ---------------- RECEIVER DECRYPTION (HUB RELAY) ----------------
    receiver_kyber_sk = users[receiver]["kyber_sk"]
    
    # Decapsulate Kyber secret using Receiver's Secret Key
    recovered_shared_secret = ML_KEM_768.decaps(receiver_kyber_sk, kyber_cipher)
    recovered_aes_key = hashlib.sha3_512(recovered_shared_secret).digest()[:32]
    
    # Decrypt AES
    decrypt_cipher = AES.new(recovered_aes_key, AES.MODE_GCM, nonce=cipher.nonce)
    try:
        decrypted_message = decrypt_cipher.decrypt_and_verify(transmission_ciphertext, tag).decode('utf-8')
    except Exception:
        print("⚠️ AES Tag Verification Failed.")
        return

    # Forward the safely decrypted message
    safe_packet = {
        "sender": sender,
        "text": decrypted_message,
        "ts": timestamp,
        "cipher_hex": base64.b64encode(transmission_ciphertext).decode()[:25] + "...",
        "hash": hashlib.sha3_512(transmission_ciphertext).hexdigest()
    }

    print("\n" + "="*45)
    print("🛡️  Q-SHIELD SECURE PACKET RELAY")
    print(f"STREAM    : {sender} -> {receiver}")
    print(f"ALGORITHM : ML-KEM-768 & ML-DSA-44 (PURE PYTHON)")
    print(f"INTEGRITY : CRYSTALS-DILITHIUM VERIFIED")
    print(f"HASH      : {safe_packet['hash'][:32]}...")
    print("="*45)

    await sio.emit("receive_secure_message", safe_packet, to=users[receiver]["sid"])

@sio.event
async def disconnect(sid):
    for user in list(users):
        if users[user]["sid"] == sid:
            security_log("NODE_OFFLINE", "INFO", user)
            del users[user]
            break
    await sio.emit("updateUserList", list(users.keys()))

if __name__ == '__main__':
    print("\n" + "X"*45)
    print("🛡️  Q-SHIELD PQC BACKEND (PURE PYTHON EDITION)")
    print("STATUS    : SECURE KERNEL READY")
    print("LAYER 1   : REAL ML-KEM-768 TUNNEL")
    print("LAYER 2   : REAL ML-DSA-44 SEAL")
    print("LAYER 3   : AES-256-GCM CLASSICAL SHIELD")
    print("X"*45 + "\n")
    web.run_app(app, port=5000)