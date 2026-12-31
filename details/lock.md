# mutual Fusion, the lock: rules L1 to L12

*This document is a part of the standard [mutual Sync and mutual Fusion](../sync-fusion-standard-v0.1.md), version 0.1. It holds the L rules in full.*

The lock is encryption on the device. While it is on, everything that the sensors record is encrypted as it is written, and only the owner of the recording, and anybody the owner allows, can decrypt it.

## What the lock is for

Recordings are made far from their owner: a company orders them, and other people wear the devices, at their own sites, for days or weeks. Until a recording is uploaded, it remains on a memory card in a device that the owner cannot see. Three things go wrong on its way to the owner.

- **A card is copied.** Removing a card and copying it takes a minute. The copy can be sold to somebody else, and the owner, who paid for the work, does not learn of it.
- **A device is lost or stolen.** Days of recordings go with it, including the faces, the voices and the rooms of the people in them.
- **Recordings stay behind.** On their way to the owner, recordings pass through computers at the recording site, and copies remain there.

The lock addresses all three in the same way. What a device writes can be decrypted only with the owner's private key, and that key is not in the device. If the owner is somebody other than the recording site, the key was never at the site. A copied card, a stolen device or a forgotten copy then holds no image, no sound and no sensor reading that anybody there can read. A few small files that describe the recording may stay readable ([L6](#l6-what-is-encrypted)).

Some owners want unencrypted files instead, so the lock is a choice. If a product claims the level **mutual Fusion Locked**, the rules below hold whenever the lock is on.

## How the lock works, step by step

**The lock is not our invention.** It is an existing format for encrypting files, called `age`, which was designed by Filippo Valsorda and Ben Cartwright-Cox. Its specification is public: [c2sp.org/age](https://c2sp.org/age). A free program for it, by Filippo Valsorda, is at [github.com/FiloSottile/age](https://github.com/FiloSottile/age); version 1.0 of this program was released in 2021. A second free program, written from scratch in another programming language, writes and reads the same files: [github.com/str4d/rage](https://github.com/str4d/rage). This standard uses the format as it is, without additions or changes, for two reasons. An encryption method that many people have studied is safer than a new one, and an owner can decrypt the files with a program that does not come from the maker of the device.

![The device, the card and the cloud cannot read a locked recording. The owner and the buyer can](../figures/lock.svg)

The lock uses public-key encryption, with a pair of keys. The `age` format has its own names for the two.

- The public key is called a *recipient*. It is one line of text that can be given to anyone, and it can only encrypt.
- The private key is called an *identity*. Only the private key decrypts what was encrypted for its recipient. This standard uses the terms recipient and private key.

1. **The owner generates the key pair.** A free program does this in a second, on a computer of the owner. A key service can generate the pair instead ([where the private key lives](#where-the-private-key-lives)). The private key stays where it was generated.
2. **The recipient goes to the devices.** It is not secret, so it can be sent by mail. It only has to be the right one, and the owner can check this, because the description of every recording names it ([L7](#l7-who-can-switch-it)). Whoever sets up a device stores the recipient there. A device should be able to hold more than one recipient ([L9](#l9-the-owner-decides-where-the-private-key-lives)). An owner should give it two: the second private key is a spare, kept away from every network, in case the first is lost (L9). The two are of the same class, both post-quantum or both not, because one file should not be encrypted for both classes ([L4](#l4-no-mixing)). The owner can also add somebody else, for example the maker of the device, who can then decrypt the recordings too. Each private key decrypts a recording by itself, and none needs the others.
3. **The device encrypts every file while it writes it.** Version 1 of the `age` format ([c2sp.org/age](https://c2sp.org/age)) does this in four parts.
   - *The file key.* For each file the device generates a new random key of 128 bits, the file key.
   - *The content.* The device derives a key for the content from the file key, with HKDF-SHA-256 and a random nonce of 16 bytes that is new for every file. With that key it encrypts the content in chunks of 65 536 bytes, using ChaCha20-Poly1305, a method of authenticated encryption: every chunk receives an authentication tag of 16 bytes, and if anything in the chunk is changed later, the tag no longer matches. The nonce of a chunk contains its number and a flag for the last chunk, so chunks cannot be swapped, left out or cut off without this being noticed.
   - *The file key, once for each recipient.* The device encrypts the file key for the recipient and writes the result into the header of the file. For a recipient of the kind `mlkem768x25519`, the kind that [L3](#l3-post-quantum-keys-are-accepted) requires, it uses HPKE (RFC 9180). A key encapsulation that combines ML-KEM-768 and X25519 yields a secret that only the holder of the private key can recover. RFC 9180 does not itself contain this combination; the specification of `age` takes it from an Internet-Draft, which it names. A key is derived from the secret, and the file key is encrypted under that key. For a recipient of the older kind `X25519`, the device generates a key pair for this one file, performs a key agreement with the recipient on Curve25519, derives a key from the result and encrypts the file key under it. It then discards this key pair. If the device holds several recipients, it does this once for each of them, and the header receives one entry for each.
   - *The header.* The header ends with a message authentication code, HMAC-SHA-256 under a key that is derived from the file key, so a changed header is noticed too.

   When the file is closed, the device discards the file key. From then on the device cannot decrypt the file either.
4. **The files stay encrypted.** On the card, in transit and in storage they are the same encrypted files. The description of the recording states for which recipients they were encrypted (L7).
5. **The owner decrypts them.** The private key decrypts the file key from the header of a file. The file key yields the key for the content, and the content is decrypted chunk by chunk. The tag of every chunk is checked as the chunk is read, so a chunk that was changed is noticed. The tags show that the content is what was encrypted. They do not show who encrypted it ([where the lock ends](#where-the-lock-ends)).

*An example.* A robotics company orders 200 hours of household work from a recording site in another country. The robotics company is the owner of these recordings. It generates a key pair, keeps the private key on its own server and sends the recipient to the site. The site records for three weeks, and its cards, computers and uploads hold the recordings only as encrypted files. Somebody at the site copies a card and offers the copy to another company. The copy cannot be decrypted, so there is nothing to sell. The owner's server decrypts the files as they arrive and checks them.

Later the owner sells some of these sessions to a laboratory that trains models. The laboratory is the buyer. It generates a key pair of its own and sends its recipient to the owner. The owner's server decrypts the sessions and encrypts the copies for the buyer's recipient ([L12](#l12-a-buyer-gets-a-copy-for-the-buyers-own-key)), and the buyer decrypts them with its own private key. The owner's private key was never handed over, and the buyer can decrypt nothing else that belongs to the owner.

**The lock and a cloud.** An owner may keep the recordings in a cloud, and the lock works there:

- **Storing.** To a cloud, an encrypted file is a file like any other, which it stores and returns. The cloud cannot read the file as long as the private key is not in that cloud.
- **The cloud's own encryption is a different thing.** Many storage services themselves encrypt what they store. In the usual setting the service keeps the key for this, and whoever is allowed to fetch a file receives it in readable form. This encryption therefore does not replace the lock. It does not interfere with the lock either, because an encrypted file is simply encrypted a second time.
- **Decrypting.** A cloud does not have to know the `age` format. A program of the owner decrypts the files there, with a free `age` program or library. The private key can be kept in the cloud's key service, so that only a program that was given the right can use it. [Where the private key lives](#where-the-private-key-lives) describes how. The owner then relies on the provider too, because the key and the decrypted recordings are on its machines. One consequence is that a service that reads data by itself, for example a training service, cannot read encrypted files. A program of the owner has to decrypt them first.

An owner should also know the following:

- **A lost private key is a lost recording.** There is no second way to decrypt it, neither for the maker of the device nor for anybody else. An owner should therefore encrypt for two recipients and keep the second private key away from every network (L9).
- **The lock is more than an encrypted connection.** An encrypted connection, the kind that every web shop has, protects data in transit between two computers. At both ends the data is readable again: on the card, and on the server that stores it. With the lock of this standard, files are encrypted in the device and decrypted at the owner. In between they stay encrypted wherever they are stored, so whoever stores them cannot read them.
- **Everything depends on the recipients.** Whoever puts a recipient on a device decides who can decrypt its recordings. Somebody who can add a recipient of their own can decrypt the recordings as well. A maker therefore states who can change the recipients, and an owner checks on arrival for whom a recording was encrypted (L7).

## Who can do what while the lock is on

| Who | Holds | Can | Cannot |
|---|---|---|---|
| The recording site: the operator, and the company the operator works for | The devices, their cards, a recipient | Record. See that a recording exists and which files have arrived ([D2](record.md#d2-delivered-means-confirmed)). Estimate from the size of the files how long it is ([L8](#l8-the-limits-are-stated)). See its exact length and whether rows were lost, if the maker keeps these files readable ([L6](#l6-what-is-encrypted)). Assess the timing of a session without decrypting it, if the logs of exchanges are readable ([T12](tests.md#t12-timing-without-the-key)). Aim a camera, if the device has a preview, the statement lists it, and the owner has switched it on ([L10](#l10-other-ways-out-are-declared)) | Decrypt an image, a sound or a tag |
| Whoever carries or stores the files on the way | Encrypted files | Check that a file arrived intact (D2) | Decrypt a file, or change a part of one without this being noticed when the file is decrypted ([L1](#l1-an-open-format)). The lock does not detect a whole new file that is put in its place (L8) |
| The owner | The private key, in a place of the owner's choice ([L9](#l9-the-owner-decides-where-the-private-key-lives), [where the private key lives](#where-the-private-key-lives)) | Decrypt everything, check it, add to it, and pass it on | |
| A buyer | A copy that was encrypted for the buyer's own recipient ([L12](#l12-a-buyer-gets-a-copy-for-the-buyers-own-key)) | Decrypt that copy | Decrypt anything else that belongs to the owner |

## Where the lock ends

A lock on files does not make a device safe from the person who holds it. The lock has these limits:

- **A changed device.** Somebody who can change the device itself, its software or its electronics, can make it write unencrypted files or encrypt for a recipient of their own. The lock does not prevent this. Whether a device can be changed depends on how it is built, and this standard has no rule for it.
- **A second device.** The person who holds a device with the lock on can record the same work with another device that has no lock.
- **No proof of origin.** An encrypted file does not show where it came from ([L8](#l8-the-limits-are-stated)).

What the lock leaves open is covered by other means, or not at all. These means are the way a device is built, signatures ([C2](claims.md#c2-a-statement-comes-first)), and the contract between the owner and the recording site.

## The rules

### L1. An open format

Encrypted files are in the `age` format, version 1, as described in version 1.1.0 of its specification ([c2sp.org/age@v1.1.0](https://c2sp.org/age@v1.1.0)). They are in its binary form, not in the armored text form (PEM) that the format also has. Each file that is encrypted is encrypted individually, and `.age` is added to its name.

- *Why.* The format is published, and several independent programs read it. The content is encrypted in chunks of 65 536 bytes, each with an authentication tag of its own, and a chunk that was changed fails the check of its tag. A change or a cut is therefore always noticed. A program that reads a long file chunk by chunk may already have passed on the earlier chunks when it reaches the damage. It must never pass on the result as a whole file. The chunks before the damage are unchanged since they were encrypted, because every chunk is checked together with its place in the file. A program can therefore still read a file that was cut short, for example when a device lost power, up to its last whole chunk. What the device had not yet put into a whole chunk is gone. In a file that grows slowly, such as a table of times, one chunk holds many seconds, so a device does well to begin a new file often. Version 0.1 has no field that marks such a file as cut. A file that a device never closed is on no list ([D1](record.md#d1-a-list-of-files)), and the rows that it would have held are not counted as lost, because they lie after the last row of a run ([F5](record.md#f5-lost-rows-can-be-detected)). This is on the list of [open points](open-points.md).
- *Check.* Decrypt an encrypted file with a standard `age` program and the private key.

### L2. No private key on the device

A device holds recipients only. It can encrypt, but once it has closed a file, it cannot decrypt it ([how the lock works](#how-the-lock-works-step-by-step), step 3). A private key cannot be taken out of a device, because there is none in it.

- *Why.* Devices are lost, stolen and taken apart.
- *Check.* The statement states this and names where recipients are stored. A tester who is given everything that is stored on the device finds nothing in it that decrypts an encrypted file from that device.

### L3. Post-quantum keys are accepted

The `age` format has several kinds of recipients, which differ in the mathematics behind the key. The statement names the kinds that the device accepts. The device must accept the kind called `mlkem768x25519`. This kind is *post-quantum*: it is designed to withstand a large quantum computer as well, a machine that does not exist today and that could break the older kinds. A device may also accept the older kind called `X25519`, and the kinds made for private keys that live in hardware or in a key service. It does not accept the passphrase kind of the format, because a passphrase is a secret, and a device that holds one can decrypt ([L2](#l2-no-private-key-on-the-device)).

If a device accepts a kind that is not post-quantum, the statement says in plain words what that means: a recording that is encrypted for such a recipient can be copied today and decrypted in some future year by whoever then has a large quantum computer.

- *Why the post-quantum kind is required.* A recording has to remain secret for many years, because it contains faces, voices and rooms. The makers of the `age` format no longer consider `X25519` keys sufficient for such files, and they tell users to change to post-quantum keys ([their note](https://age-encryption.org/pq-warning), read on 29 December 2026). Since version 1.4.0 of December 2026, the `age` program generates post-quantum key pairs unless it is told otherwise, and it warns whenever a key of an older kind is used. The note says that a later version will refuse to encrypt for the older kinds unless the user allows it. An owner who generates a key pair with a current `age` program therefore obtains a recipient of the kind `mlkem768x25519`, and a device that accepted only `X25519` could not use it.
- *Why `X25519` may stay.* Programs began to support the post-quantum kind only recently: the `age` program with version 1.3.0 of December 2025, and the second program named [above](#how-the-lock-works-step-by-step), `rage`, with version 0.13.0 of December 2026. An older program needs an add-on for it (`age-plugin-pq`, from the same project as `age`), if it can take add-ons at all. An owner who has neither a newer program nor the add-on needs the older kind for a while.
- *Check.* Generate a key pair of the kind `mlkem768x25519` with a standard `age` program. Encrypt a test recording for its recipient on the device, and decrypt it with that program. The statement names every other kind that the device accepts.

### L4. No mixing

If a session is called post-quantum, every recipient of every one of its files is of a post-quantum kind. Whoever breaks one recipient of another kind among them can decrypt everything.

The format itself goes further. Its specification says that one file should not be encrypted for recipients of both classes, post-quantum and not, and version 1.4.0 of the `age` program refuses to create such a file. Because this standard uses the format as it is, all recipients of one file should be of one class, and a spare key ([L9](#l9-the-owner-decides-where-the-private-key-lives)) should be of the same class as the main key.

### L5. Encrypted or not recorded

If the lock is on and the device cannot encrypt, for example because no recipient can be used, the device does not record, and it tells the user. It never falls back to unencrypted files.

- *Why.* An unnoticed fallback to unencrypted recording is worse than having no lock, because the owner believes that the data is protected.
- *Check.* Test [T10](tests.md#t10-lock-that-cannot-encrypt) gives the device a damaged recipient, and the device refuses to record.

### L6. What is encrypted

When the lock is on:

| Encrypted, always | May stay readable |
|---|---|
| All rows and contents of the sensor streams: images, depth, sound, motion, touch, force, joints and poses | The session record. On a device: the description of its own recording, with the session name, the serial number of the device, its role and its figures |
| Tags | The logs of exchanges (`sync`) |
| Logs that describe what was seen, such as the log of blurred faces | The stream of the kind `health`: lost rows, temperature, free space |
| | The calibration |
| | The list of files |
| | Settings of the device and its log of events, as long as they say nothing about what was seen or heard |

The statement lists every file that stays readable and gives the reason. Nothing readable may allow an image or a sound to be reconstructed. One file always stays readable: the description of a device's own recording, because [L7](#l7-who-can-switch-it) needs it.

- *Why the logs of exchanges may stay readable.* With these logs and the figures of the devices, the timing of a session can be assessed without decrypting a single image, by the operator before upload or by a buyer before paying. Readable files are not protected by the lock. To a buyer they prove something only if they are signed ([C2](claims.md#c2-a-statement-comes-first)), or if the buyer trusts whoever hands them over.
- *Check.* In an encrypted recording, open every file whose name does not end in `.age`. None of them shows what the cameras or microphones recorded.

### L7. Who can switch it

The statement says who can switch the lock on and off, and who can change the recipients, and how. It states plainly whether the person who holds the device can do so. The readable description of every recording names in full each recipient that its files were encrypted for. The session record states whether the lock was on from the first row to the last.

- *Why.* A lock that the person holding the device can switch off protects against a lost or stolen memory card, but it does not protect against that person. A product whose lock this person can switch off and one whose lock this person cannot switch off are both honest products, but they are different products, and a customer must be able to tell which one this is.
- *Why the recipients are written down.* Whoever can add a recipient can decrypt the recordings. A recipient is not secret, so writing it down costs nothing, and an owner then sees on arrival whether a recording was encrypted for the owner alone or for somebody else as well. The description is the device's own assertion, in a readable file, and it can be relied on as long as the device has not been modified ([L8](#l8-the-limits-are-stated)). That the owner is among the recipients is shown in one way only: the owner's private key decrypts the file.
- *Check.* Encrypt a test recording for two recipients that the tester generated. Its description names these two and no other. The header of each encrypted file has two entries, not counting entries that decrypt nothing if the statement names them ([L9](#l9-the-owner-decides-where-the-private-key-lives)). The program `age-inspect`, which comes with current versions of `age`, prints the kinds of recipients in a header without any key.

### L8. The limits are stated

The statement gives these limits in its own words:

- The lock does not hide how large the files are, how long the session was, or how many images it has.
- It does not hide what is in the readable files.
- It does not prove who made a file. Anyone who has a recipient can make an encrypted file for it. Encryption is not a signature.
- It does not protect against somebody who changes the device itself, and it does not stop anybody from recording the same scene with a second device ([where the lock ends](#where-the-lock-ends)).

- *Why.* A lock is easily taken for more than it is. Somebody who reads "encrypted" may think that nothing at all can be learned about a recording, or that an encrypted file must have come from the device. Neither is true, and the statement has to state this.

### L9. The owner decides where the private key lives

The owner decides where the private key lives. The statement names the places that the maker's tools support: a file on a computer, a hardware token, or a key service ([where the private key lives](#where-the-private-key-lives)). The maker of the device is not a recipient unless the owner adds it. No recipient is built in. A device should accept at least two recipients, so that an owner can keep a second private key in reserve.

- *Why.* Whoever holds the private key can read everything, so where it lives is the owner's choice. A maker that could read its customers' recordings without being asked would hold the one key that matters. A private key that is lost cannot be replaced, and what was encrypted for it alone stays encrypted for good. A second recipient, whose private key is kept away from every network, insures against this.
- *Check.* Encrypt a test recording for one recipient that the tester generated. The tester's private key decrypts it. The header of an encrypted file is readable text, and it has one entry for every recipient: here it has one entry and no more. If the program that encrypts adds entries that decrypt nothing, as some programs for this format do on purpose, the statement states this.

### L10. Other ways out are declared

If the device can show or send images or sound in any other way while the lock is on, the statement lists each of these ways, for example a preview, snapshots for a dashboard or a live view. For each it states what leaves the device, to whom, in what quality, and that it is off until the owner switches it on.

- *Why.* If the card is encrypted but a preview is open, the recording is only half protected.

### L11. The session file is encrypted again

A session file made from encrypted recordings is encrypted for the owner's recipients before it is stored. Until the owner passes it on ([L12](#l12-a-buyer-gets-a-copy-for-the-buyers-own-key)), decrypted data exists only where the private key was used. The readable files of [L6](#l6-what-is-encrypted) may be kept beside the encrypted session file as files of their own. The session record lists them.

- *Why.* Otherwise the session file would be the one copy of the recording that anyone can read, and the lock on the devices would protect nothing that matters.
- *With the tools of this standard.* The tools hold no key. On a computer of the owner, decrypt every file next to its encrypted version, then run the converter or the kit ([the command](layouts.md#with-the-lock-on)). Encrypt the session file, and delete the decrypted files.

### L12. A buyer gets a copy for the buyer's own key

When an owner passes on an encrypted session, the copy is encrypted for a recipient that the buyer generated. If the two parties have agreed on unencrypted files, the copy is unencrypted. In both cases the owner's private key is never handed over. The copy keeps the session name, and every row keeps its `clock_run` and its `seq`. What the owner changed or added on the way is declared ([F4](record.md#f4-changes-are-declared), [F13](record.md#f13-what-a-person-adds-later-is-kept-apart)).

- *Why.* A private key decrypts everything that was ever encrypted for its recipient, including the owner's other sessions and those that other buyers paid for. The buyer's private key decrypts the buyer's copy and nothing else. A copy that kept its names can be traced back to its recording ([U12](training.md#u12-keep-the-way-back)), and it is recognised if it turns up a second time ([D7](record.md#d7-counted-once)).
- *Check.* The buyer decrypts an encrypted copy with its own private key. The session name is the one on the list that the owner gave.

## Where the private key lives

The lock is as strong as the place where the private key is kept. This place can be a file, a hardware token or a key service:

| The private key is | Who can decrypt | If the computer is stolen or broken into |
|---|---|---|
| A file on a computer | Whoever can read the file | The thief has the key, and can decrypt every recording that was ever encrypted for it |
| Inside a hardware token | Whoever holds the token and knows its code | The key cannot be copied out of the token. Whoever controls the computer may still use it while the token is plugged in and unlocked |
| Inside a key service (the strict way below) | Programs and people who were given the right to ask the service | The key is not on the computer. The right to ask can be taken away, and every use can be logged |

For a post-quantum key, the second row holds only in part on the tokens that the makers of `age` describe in [their note](https://age-encryption.org/pq-warning). Such a key has two parts: one for an elliptic curve, and a post-quantum one. The token keeps the part for the curve in such a way that it cannot be copied. The post-quantum part is stored as data under the token's code, so whoever has the token and the code can read it out. Today that part decrypts nothing without the other one. A large quantum computer, however, could compute the other one from the recipient, which is public. Whoever has the token, its code and such a computer therefore has the whole key.

**An example with a cloud.** The owner uses two services of a cloud provider: a storage service, which keeps the files, and a key service, which keeps keys and performs the operations with them itself. We did not run this example with any provider's services. Before building on it, compare it with the provider's documentation.

*Storage ([D2](record.md#d2-delivered-means-confirmed) and [D4](record.md#d4-nothing-is-overwritten)).* A device uploads an encrypted file to the owner's storage through a link that allows uploading a file of this one name, for a short time. The following measures help here, if the storage service offers them:

- *Refuse wrong content.* The upload names the SHA-256 of the file, and the service refuses content that does not match it. Some services can check only another value, such as a CRC32C or an MD5. Such a value detects transfer errors too, so use what the service offers. Examine the case of large files, which are often uploaded in parts. The service may then check each part, and keep for the whole file a value that is computed from the values of the parts. That value is not the SHA-256 of the file.
- *Refuse a second file of the same name.* On many services this is a condition that the upload itself carries, and an upload without it replaces the stored file. The link, or a rule of the storage, therefore has to demand the condition. Then no upload can replace a stored file (D4). A refusal states only that the name is taken. It does not state that the first file was confirmed (D2). If it was not, the second arrival is kept as well, under another name and with a link of its own.
- *Keep a stored file from being changed or deleted for a set time.* On some services this alone does not refuse a second upload under the same name, so the measure before it is needed as well.

All of this concerns the upload, and it is not yet D2. A program of the owner then reads the stored file back and compares its size and its SHA-256 with the list. Only then is the device told that the file was delivered ([D3](record.md#d3-deleted-only-after-the-confirmation)).

*Key service, the simple way.* The private key is a file, and this file is itself encrypted under a key that never leaves the key service. A training job that was given the right asks the service to decrypt the file into the job's memory, decrypts the session with it, and discards the key when it ends. Every request can be logged. This works with every kind of recipient whose private key is a file, including the post-quantum kind of [L3](#l3-post-quantum-keys-are-accepted). Its limit is that the private key exists in the memory of that job while it runs. A job that copies the key keeps it, even after its right was taken away. The log shows only that the key was fetched, and does not show which recordings were decrypted with it.

*Key service, the strict way.* The private key is generated inside the key service and never leaves it. The recipient on the device is the matching public key, of the kind that the `age` format has for keys kept in hardware (`p256tag`). This kind is not post-quantum, so a session that is encrypted for it cannot be called post-quantum ([L4](#l4-no-mixing)). Because all recipients of one file should be of one class (L4), the spare key ([L9](#l9-the-owner-decides-where-the-private-key-lives)) is then of a kind that is not post-quantum either. Since version 1.4.0 the `age` program warns about this kind, and its makers say that a later version will refuse to encrypt for it unless the user allows that. To decrypt a file, the private key is needed for exactly one step, and the service performs that step: a key agreement (ECDH) on the curve P-256. The key service therefore has to offer this operation, and it has to return the raw result. Not every key service does. Some offer keys on this curve for signatures only. All other steps are performed by the job that asks. The job sees secrets that decrypt this one file, but it never sees the private key.

We checked this on the published test vectors of the encryption scheme behind that kind of recipient (RFC 9180, the cipher suite with P-256 and ChaCha20-Poly1305). A stand-in for the key service that can perform only the one step was enough to arrive at every expected value. The script of that check is not part of the reference package. We did not call the key service of any provider, and we did not decrypt a real `age` file this way. We found no ready-made program that does it for this kind of recipient.

A further caution concerns the header of an encrypted file, which has an entry for every recipient. Since version 1.4.0 of December 2026, the `age` program writes that entry in a new form for recipients of this kind (`p256tagv2`), and for the corresponding post-quantum kind (`mlkem768p256tagv2`). The recipients themselves did not change. The published specification still describes the older forms. The new ones are proposed there, and the proposal had not yet been accepted when we read it on 29 December 2026. Programs for hardware keys have to be updated before they can decrypt files made by the new version. Check both forms before building on this.

*Post-quantum.* To decrypt for a post-quantum recipient, two private keys are needed: one for ML-KEM-768, and one for a key agreement on an elliptic curve. For the kind `mlkem768x25519` of L3 the curve is Curve25519, and the key file holds one secret from which both keys are computed. For the post-quantum kind that `age` has for keys kept in hardware (`mlkem768p256tag`) it is P-256. A key service can replace the key file only if it offers one operation that performs both steps, or one operation for each of them. Ask the provider which of them it offers, and, for two operations, whether one program may use both keys together. We did not test this. The simple way above does not need it, because there the private key is a file.
