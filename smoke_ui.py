"""Uji UI otomatis dengan dialog file simulasi; hanya menggunakan data fiktif."""
import tempfile
import os
from pathlib import Path
from unittest.mock import patch
import tkinter as tk
from PIL import ImageGrab
from app import App

with tempfile.TemporaryDirectory() as tmp:
    folder = Path(tmp)
    root = tk.Tk(); root.geometry('1000x680+20+20')
    a = App(root, folder/'vault'); root.update()
    def screenshot(name):
        root.update(); root.update_idletasks()
        x,y = root.winfo_rootx(), root.winfo_rooty()
        ImageGrab.grab(bbox=(x,y,x+root.winfo_width(),y+root.winfo_height())).save(name)
    def widgets(w, cls):
        return [c for c in w.winfo_children() if isinstance(c,cls)] + [i for c in w.winfo_children() for i in widgets(c,cls)]
    def click(text):
        next(b for b in widgets(root,tk.Button) if b.cget('text')==text).invoke(); root.update()
    screenshot(Path(os.environ.get('SCREENSHOT_DIR', '.')) / 'Brankas_Tampilan_Login.png')
    pw='Demo-Kelompok5!2026'
    for ent in widgets(root,tk.Entry): ent.insert(0,pw)
    click('Buat brankas'); assert a.vault.unlocked
    src=folder/'Rekam_Medis_Demo.txt'; src.write_bytes(Path('contoh/Rekam_Medis_Demo.txt').read_bytes())
    with patch('app.filedialog.askopenfilename',return_value=str(src)), patch('app.messagebox.showinfo') as msg:
        click('+ Tambah dokumen'); assert msg.called
    assert len(a.tree.get_children())==1
    a.tree.selection_set(a.tree.get_children()[0]); root.update()
    screenshot(Path(os.environ.get('SCREENSHOT_DIR', '.')) / 'Brankas_Tampilan_Dashboard.png')
    out=folder/'salinan.txt'
    with patch('app.messagebox.askyesno',return_value=True), patch('app.filedialog.asksaveasfilename',return_value=str(out)), patch('app.messagebox.showinfo'):
        click('Buka / simpan salinan')
    assert out.read_bytes()==src.read_bytes()
    click('Lihat ciphertext'); assert widgets(root,tk.Toplevel)
    for w in widgets(root,tk.Toplevel): w.destroy()
    backup=folder/'backup.zip'
    with patch('app.filedialog.asksaveasfilename',return_value=str(backup)), patch('app.messagebox.showinfo'):
        click('Cadangkan')
    import zipfile
    with zipfile.ZipFile(backup) as z: assert len(z.namelist())==2 and 'vault.keycheck' in z.namelist()
    click('Kunci brankas'); assert not a.vault.unlocked
    widgets(root,tk.Entry)[0].insert(0,'Password-salah-123')
    with patch('app.messagebox.showerror') as msg:
        click('Buka brankas'); assert msg.called and not a.vault.unlocked
    ent=widgets(root,tk.Entry)[0]; ent.delete(0,'end'); ent.insert(0,pw)
    click('Buka brankas'); assert a.vault.unlocked
    dest=a.vault.records()[0]; b=bytearray(dest.read_bytes()); b[-1]^=1; dest.write_bytes(b)
    click('Muat ulang'); assert a.tree.item(a.tree.get_children()[0],'values')[2]=='Gagal verifikasi'
    a.tree.selection_set(a.tree.get_children()[0]); root.update()
    with patch('app.messagebox.showerror') as msg:
        click('Buka / simpan salinan'); assert msg.called
    a.last_activity-=301; a.timeout(); assert not a.vault.unlocked
    root.destroy()
    print('PASS: setup, import, ekspor identik, ciphertext, backup, lock, password salah, buka ulang, tamper, auto-lock.')
