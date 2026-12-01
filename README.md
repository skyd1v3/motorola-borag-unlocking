# motorola-borag-unlocking
Information gathering, building a case for unlocking and installing GSI or custom ROM on Moto XT2239-9.

### Some details
- Seems to be that LineageOS has a repo open for motorola 6765, which is exactly the SoC this phone has → https://github.com/LineageOS/android_kernel_motorola_mt6765
- Bootloader unlock wall of shame gives me everything I need to know. Not specifics, but yes detailed elements for diagnosis https://github.com/zenfyrdev/bootloader-unlock-wall-of-shame/blob/main/brands/motorola/README.md
- Current status is: I managed to get into the phones BROM by using mtkclient, but ended the connection abruptly and now every time I try to do this again, I get handshake failures. Most likely BROM got into a state in which new connections are not possible, and my suspicion is that to reset this, I need to de-attach the battery in order to force poweroff and BROMs state this way, then try again. The problem is the phones lid is glued to the back, so if I want to de-plug the battery, I'd need to bring the phone to a repair-service where they could un-glue the lid.
