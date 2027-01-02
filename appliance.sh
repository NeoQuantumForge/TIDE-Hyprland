#!/usr/bin/env bash
# Release engineering only. Run on a fresh, disposable Ubuntu runner after
# live_vm.sh has completed a BIOS install to the new virtual SATA disk.
set -euo pipefail
[[ "$PWD" == /tmp/tmp.* && -f disk.qcow2 && ! -L disk.qcow2 && ! -e tide.raw ]]
out=$1
name=tide-horizon-5.1.0-x86_64
qemu-img convert -f qcow2 -O raw disk.qcow2 tide.raw
test "$(stat -c%s tide.raw)" = 42949672960
rm disk.qcow2
mkdir target
loop=$(sudo losetup --find --show --partscan "$PWD/tide.raw")
[[ $loop =~ ^/dev/loop[0-9]+$ ]]
detach() {
    if mountpoint -q target; then sudo umount target; fi
    sudo losetup -d "$loop"
}
trap detach EXIT
sudo udevadm settle
sudo mount "${loop}p3" target
sudo test -f target/home/aurelian/.config/hypr/hyprland.lua
sudo test ! -e target/opt/tide
# The guest has never started. Replace even the installer-created shadow
# entry, discard machine-specific state, and provision secrets inside each VM.
sudo chroot target /usr/bin/bash -eu <<'GUEST'
export PATH=/usr/bin LANG=C
touch /dev/null
usermod -p '!' aurelian
rm -f /etc/shadow- /etc/gshadow- /etc/machine-id /var/lib/dbus/machine-id /var/lib/systemd/random-seed
rm -rf /etc/pacman.d/gnupg /var/log/journal/*
touch /etc/machine-id
mkdir -p /var/lib/dbus
ln -s /etc/machine-id /var/lib/dbus/machine-id
# Physical device firmware belongs on the laptop ISO. Avoid invoking initramfs
# hooks on the runner. The installed kernel already includes AHCI support.
pacman -Qq | grep -E "^linux-firmware($|-)" > /tmp/tide-fw
mapfile -t fw < /tmp/tide-fw
rm /tmp/tide-fw
(( ${#fw[@]} > 0 ))
pacman -Rdd --noconfirm --noscriptlet --dbonly "${fw[@]}" sof-firmware
rm -rf /usr/lib/firmware
mkdir -p /usr/lib/firmware /usr/local/sbin
cat > /usr/local/sbin/tide-welcome <<'WELCOME'
#!/usr/bin/bash
set -eu
echo 'TIDE Horizon   /   Preparing your local package keyring…'
pacman-key --init >/var/log/tide-firstboot.log 2>&1
pacman-key --populate archlinux >>/var/log/tide-firstboot.log 2>&1
echo 'TIDE Horizon   /   Choose a new password for aurelian. Use the US keyboard.'
until passwd aurelian; do sleep 2; done
echo 'Sign in as aurelian with your new password.'
touch /var/lib/tide-initialized
WELCOME
chmod 755 /usr/local/sbin/tide-welcome
cat > /etc/systemd/system/tide-welcome.service <<'UNIT'
[Unit]
Description=Initialize TIDE appliance
ConditionPathExists=!/var/lib/tide-initialized
After=systemd-user-sessions.service
Before=getty@tty1.service
[Service]
Type=oneshot
StandardInput=tty
StandardOutput=tty
StandardError=tty
TTYPath=/dev/tty1
TTYReset=yes
TimeoutStartSec=infinity
ExecStart=/usr/local/sbin/tide-welcome
[Install]
WantedBy=multi-user.target
UNIT
ln -s ../tide-welcome.service /etc/systemd/system/multi-user.target.wants/tide-welcome.service
printf 'TIDE Horizon   /   Sign in as aurelian\n' > /etc/issue
grep -q '^aurelian:!:' /etc/shadow
grep -q '^root:!' /etc/shadow
if [[ -f /dev/null ]]; then rm -f /dev/null; fi
GUEST
sudo fstrim -v target
sudo umount target
sudo e2fsck -fn "${loop}p3"
detach
trap - EXIT
# Compare the exported disk to the cleaned offline filesystem.
qemu-img convert -f raw -O vmdk -o subformat=streamOptimized,adapter_type=lsilogic,hwversion=13 tide.raw "$name.vmdk"
qemu-img compare -f raw -F vmdk tide.raw "$name.vmdk"
rm tide.raw
size=$(stat -c%s "$name.vmdk")
echo "Compressed virtual disk $size bytes"
# Portable OVF for Workstation, plus optional native settings for VirtualBox.
# Otherwise VBoxManage defaults to an unaccelerated 16 MB legacy adapter.
volume=$(cat /proc/sys/kernel/random/uuid)
machine=$(cat /proc/sys/kernel/random/uuid)
mac=080027$(python3 -c 'import secrets;print(secrets.token_hex(3).upper())')
cat > "$name.ovf" <<OVF
<?xml version="1.0" encoding="UTF-8"?>
<Envelope xmlns="http://schemas.dmtf.org/ovf/envelope/1" xmlns:ovf="http://schemas.dmtf.org/ovf/envelope/1" xmlns:rasd="http://schemas.dmtf.org/wbem/wscim/1/cim-schema/2/CIM_ResourceAllocationSettingData" xmlns:vssd="http://schemas.dmtf.org/wbem/wscim/1/cim-schema/2/CIM_VirtualSystemSettingData" xmlns:vmw="http://www.vmware.com/schema/ovf" xmlns:vbox="http://www.virtualbox.org/ovf/machine">
 <References><File ovf:id="file1" ovf:href="$name.vmdk" ovf:size="$size"/></References>
 <DiskSection>
  <Info>System volume</Info>
  <Disk vbox:uuid="$volume" ovf:diskId="disk1" ovf:fileRef="file1" ovf:capacity="42949672960" ovf:format="http://www.vmware.com/interfaces/specifications/vmdk.html#streamOptimized"/>
 </DiskSection>
 <NetworkSection><Info>Networking</Info><Network ovf:name="NAT"><Description>Private NAT</Description></Network></NetworkSection>
 <VirtualSystem ovf:id="TIDE-Horizon">
  <Info>Arch Linux with TIDE</Info>
  <Name>TIDE Horizon</Name>
  <OperatingSystemSection ovf:id="101" vmw:osType="otherlinux-64">
   <Info>64-bit guest</Info><Description>Arch Linux (64-bit)</Description>
   <vbox:OSType ovf:required="false">ArchLinux_64</vbox:OSType>
  </OperatingSystemSection>
  <VirtualHardwareSection>
   <Info>Virtual hardware</Info>
   <System><vssd:ElementName>Virtual Hardware Family</vssd:ElementName><vssd:InstanceID>0</vssd:InstanceID><vssd:VirtualSystemIdentifier>TIDE Horizon</vssd:VirtualSystemIdentifier><vssd:VirtualSystemType>vmx-13</vssd:VirtualSystemType></System>
   <Item>
    <rasd:AllocationUnits>hertz * 10^6</rasd:AllocationUnits><rasd:Description>CPU</rasd:Description><rasd:ElementName>2 virtual CPUs</rasd:ElementName><rasd:InstanceID>1</rasd:InstanceID><rasd:ResourceType>3</rasd:ResourceType><rasd:VirtualQuantity>2</rasd:VirtualQuantity>
   </Item>
   <Item>
    <rasd:AllocationUnits>byte * 2^20</rasd:AllocationUnits><rasd:Description>Memory</rasd:Description><rasd:ElementName>5120 MB RAM</rasd:ElementName><rasd:InstanceID>2</rasd:InstanceID><rasd:ResourceType>4</rasd:ResourceType><rasd:VirtualQuantity>5120</rasd:VirtualQuantity>
   </Item>
   <Item>
    <rasd:Address>0</rasd:Address><rasd:Description>SATA Controller</rasd:Description><rasd:ElementName>SATA</rasd:ElementName><rasd:InstanceID>3</rasd:InstanceID><rasd:ResourceSubType>vmware.sata.ahci</rasd:ResourceSubType><rasd:ResourceType>20</rasd:ResourceType>
   </Item>
   <Item>
    <rasd:AddressOnParent>0</rasd:AddressOnParent><rasd:ElementName>Arch Linux</rasd:ElementName><rasd:HostResource>ovf:/disk/disk1</rasd:HostResource><rasd:InstanceID>4</rasd:InstanceID><rasd:Parent>3</rasd:Parent><rasd:ResourceType>17</rasd:ResourceType>
   </Item>
   <Item>
    <rasd:AutomaticAllocation>true</rasd:AutomaticAllocation><rasd:Connection>NAT</rasd:Connection><rasd:ElementName>Network adapter</rasd:ElementName><rasd:InstanceID>5</rasd:InstanceID><rasd:ResourceSubType>E1000</rasd:ResourceSubType><rasd:ResourceType>10</rasd:ResourceType>
   </Item>
   <Item ovf:required="false">
    <rasd:AutomaticAllocation>true</rasd:AutomaticAllocation><rasd:ElementName>Display</rasd:ElementName><rasd:InstanceID>6</rasd:InstanceID><rasd:ResourceType>24</rasd:ResourceType>
    <vmw:Config ovf:required="false" vmw:key="enable3DSupport" vmw:value="true"/>
    <vmw:Config ovf:required="false" vmw:key="videoRamSizeInKB" vmw:value="131072"/>
   </Item>
   <Item ovf:required="false">
    <rasd:AutomaticAllocation>true</rasd:AutomaticAllocation><rasd:ElementName>Sound</rasd:ElementName><rasd:InstanceID>7</rasd:InstanceID><rasd:ResourceSubType>vmware.soundcard.hdaudio</rasd:ResourceSubType><rasd:ResourceType>35</rasd:ResourceType>
   </Item>
  </VirtualHardwareSection>
  <vbox:Machine ovf:required="false" version="1.16-linux" uuid="{$machine}" name="TIDE Horizon" OSType="ArchLinux_64" snapshotFolder="Snapshots">
   <ovf:Info>VirtualBox guest settings</ovf:Info>
   <Hardware>
    <CPU count="2"><PAE enabled="true"/><LongMode enabled="true"/></CPU>
    <Memory RAMSize="5120"/>
    <Boot>
     <Order position="1" device="HardDisk"/><Order position="2" device="None"/>
     <Order position="3" device="None"/><Order position="4" device="None"/>
    </Boot>
    <Display controller="VMSVGA" VRAMSize="128" accelerate3D="true"/>
    <BIOS><IOAPIC enabled="true"/></BIOS>
    <Network><Adapter slot="0" enabled="true" MACAddress="$mac" type="82540EM"><NAT/></Adapter></Network>
    <AudioAdapter controller="HDA" codec="STAC9221" driver="Default" enabled="true" enabledIn="false" enabledOut="true"/>
   </Hardware>
   <StorageControllers>
    <StorageController name="SATA" type="AHCI" PortCount="1" Bootable="true">
     <AttachedDevice type="HardDisk" port="0" device="0"><Image uuid="{$volume}"/></AttachedDevice>
    </StorageController>
   </StorageControllers>
  </vbox:Machine>
 </VirtualSystem>
</Envelope>
OVF
python3 -c 'import xml.etree.ElementTree as ET,sys; ET.parse(sys.argv[1])' "$name.ovf"
for f in "$name.ovf" "$name.vmdk"; do
    echo "SHA256($f)= $(sha256sum "$f" | cut -d' ' -f1)"
done > "$name.mf"
mkdir "$out"
tar --format=ustar -cf "$out/$name.ova" "$name.ovf" "$name.mf" "$name.vmdk"
tar -df "$out/$name.ova"
stat -c '%s %n' "$out/$name.ova"
test "$(stat -c%s "$out/$name.ova")" -lt 2147483648
(cd "$out" && sha256sum "$name.ova" > OVA-SHA256SUMS)
qemu-img convert -f vmdk -O qcow2 "$name.vmdk" disk.qcow2
