import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
from brankas import Vault, VaultError, read_bounded, MAX_BLOB, HEADER, atomic_write
import os
import time
import zipfile

BASE = Path(__file__).resolve().parent
NAVY, BLUE, BG, WHITE, INK, MUTED = '#17324d', '#245ea8', '#edf2f7', '#ffffff', '#203448', '#53697e'

class App:
    def __init__(self, root, vault_path=None):
        self.root = root
        self.vault = Vault(vault_path or BASE / 'brankas')
        self.rows = {}
        root.title('Brankas Dokumen Digital | Kelompok 5')
        root.geometry('1000x680')
        root.minsize(760, 580)
        root.configure(bg=BG)
        root.protocol('WM_DELETE_WINDOW', self.close)
        self.last_activity = time.monotonic()
        root.bind_all('<KeyPress>', self.activity, add='+')
        root.bind_all('<ButtonPress>', self.activity, add='+')
        root.after(10000, self.timeout)
        style = ttk.Style(root)
        style.theme_use('clam')
        style.configure('Treeview', rowheight=36, background=WHITE, fieldbackground=WHITE, foreground=INK, font=('Segoe UI', 10), borderwidth=0)
        style.configure('Treeview.Heading', background='#e5edf6', foreground=NAVY, font=('Segoe UI', 10, 'bold'), padding=8)
        style.map('Treeview', background=[('selected', '#d8e8fa')], foreground=[('selected', NAVY)])
        self.screen_lock()

    def activity(self, event=None):
        self.last_activity = time.monotonic()

    def timeout(self):
        if self.vault.unlocked and time.monotonic() - self.last_activity > 300:
            self.lock()
        self.root.after(10000, self.timeout)

    def close(self):
        self.vault.lock()
        self.root.destroy()

    def text(self, parent, text, size=11, bold=False, color=INK, bg=WHITE, **kw):
        return tk.Label(parent, text=text, font=('Segoe UI', size, 'bold' if bold else 'normal'), fg=color, bg=bg, **kw)

    def button(self, parent, text, fn, primary=False):
        return tk.Button(parent, text=text, command=fn, font=('Segoe UI', 10, 'bold'), bg=BLUE if primary else '#e8eef5', fg=WHITE if primary else NAVY, activebackground='#16477e' if primary else '#d2e1f1', activeforeground=WHITE if primary else NAVY, relief='flat', borderwidth=0, padx=14, pady=10, cursor='hand2')

    def base(self):
        for child in self.root.winfo_children():
            child.destroy()
        head = tk.Frame(self.root, bg=NAVY, padx=26, pady=16)
        head.pack(fill='x')
        self.text(head, 'BRANKAS DOKUMEN DIGITAL', 18, True, WHITE, NAVY).pack(anchor='w')
        self.text(head, 'KELOMPOK 5  /  PROYEK KRIPTOGRAFI', 9, False, '#c5d8ee', NAVY).pack(anchor='w', pady=(3,0))
        foot = tk.Frame(self.root, bg=BG, padx=24, pady=12)
        foot.pack(side='bottom', fill='x')
        self.text(foot, 'AES-256-GCM  •  Argon2id  •  Penyimpanan lokal', 9, False, MUTED, BG).pack(side='left')
        self.text(foot, 'Versi demonstrasi 1.0', 9, False, MUTED, BG).pack(side='right')

    def screen_lock(self):
        self.rows.clear()
        self.base()
        card = tk.Frame(self.root, bg=WHITE, padx=36, pady=28, highlightbackground='#d7e1ec', highlightthickness=1)
        card.place(relx=.5, rely=.53, anchor='center', width=480)
        setup = not self.vault.initialized
        self.text(card, 'Buat brankas baru' if setup else 'Buka brankas', 21, True).pack(anchor='w')
        self.text(card, 'Buat master password untuk melindungi dokumen.' if setup else 'Masukkan master password untuk mengakses dokumen.', 10, color=MUTED, wraplength=390, justify='left').pack(anchor='w', pady=(8,20))
        self.text(card, 'Master password', 10, True).pack(anchor='w')
        p = tk.Entry(card, show='•', font=('Segoe UI', 13), relief='solid', bd=1)
        p.pack(fill='x', ipady=7, pady=(5,12))
        confirm = None
        if setup:
            self.text(card, 'Ulangi master password', 10, True).pack(anchor='w')
            confirm = tk.Entry(card, show='•', font=('Segoe UI', 13), relief='solid', bd=1)
            confirm.pack(fill='x', ipady=7, pady=(5,10))
        def submit():
            pw = p.get()
            try:
                if setup:
                    if pw != confirm.get():
                        raise VaultError('Konfirmasi password tidak sama.')
                    self.vault.setup(pw)
                else:
                    self.vault.unlock(pw)
                self.activity()
                self.dashboard()
            except (VaultError, OSError) as exc:
                messagebox.showerror('Brankas', str(exc), parent=self.root)
        def toggle():
            p.configure(show='' if show.get() else '•')
            if confirm is not None: confirm.configure(show='' if show.get() else '•')
        show = tk.BooleanVar(value=False)
        tk.Checkbutton(card, text='Tampilkan password', variable=show, command=toggle, bg=WHITE, fg=MUTED, activebackground=WHITE, font=('Segoe UI', 10)).pack(anchor='w')
        self.button(card, 'Buat brankas' if setup else 'Buka brankas', submit, True).pack(fill='x', pady=(15,12))
        self.text(card, 'Minimal 12 karakter. Simpan password baik-baik; tidak ada fitur reset.' if setup else 'Dokumen tidak dapat dibuka tanpa password yang benar.', 9, color=MUTED, wraplength=390, justify='left').pack(anchor='w')
        p.focus_set()
        p.bind('<Return>', lambda e: submit())
        if confirm: confirm.bind('<Return>', lambda e: submit())

    def dashboard(self):
        self.base()
        area = tk.Frame(self.root, bg=BG, padx=24, pady=19)
        area.pack(fill='both', expand=True)
        top = tk.Frame(area, bg=BG)
        top.pack(fill='x')
        self.text(top, 'Dokumen saya', 23, True, bg=BG).pack(side='left')
        self.button(top, 'Kunci brankas', self.lock).pack(side='right')
        self.text(area, 'Brankas terbuka • Nama dan isi berkas tetap terenkripsi saat disimpan.', 10, color=MUTED, bg=BG).pack(anchor='w', pady=(3,16))
        panel = tk.Frame(area, bg=WHITE, padx=15, pady=14, highlightbackground='#d7e1ec', highlightthickness=1)
        panel.pack(fill='both', expand=True)
        tools = tk.Frame(panel, bg=WHITE)
        tools.pack(fill='x', pady=(0,12))
        self.button(tools, '+ Tambah dokumen', self.add, True).pack(side='left', padx=(0,8))
        self.button(tools, 'Buka / simpan salinan', self.export).pack(side='left', padx=(0,8))
        self.button(tools, 'Lihat ciphertext', self.cipher).pack(side='left')
        self.button(tools, 'Cadangkan', self.backup).pack(side='right')
        self.tree = ttk.Treeview(panel, columns=('name','size','state'), show='headings', selectmode='browse', height=6)
        self.tree.heading('name', text='Nama dokumen')
        self.tree.heading('size', text='Ukuran asli')
        self.tree.heading('state', text='Hasil verifikasi')
        self.tree.column('name', width=420, minwidth=200)
        self.tree.column('size', width=120, minwidth=90, stretch=False)
        self.tree.column('state', width=160, minwidth=110, stretch=False)
        self.tree.tag_configure('bad', foreground='#a22626')
        scroll = ttk.Scrollbar(panel, orient='vertical', command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side='right', fill='y')
        self.tree.pack(fill='both', expand=True)
        self.tree.bind('<Double-1>', lambda e: self.export())
        bottom = tk.Frame(area, bg=BG)
        bottom.pack(fill='x', pady=(12,0))
        self.status = self.text(bottom, '', 10, color=MUTED, bg=BG)
        self.status.pack(side='left')
        self.button(bottom, 'Muat ulang', self.refresh).pack(side='right')
        self.text(area, 'Catatan: file asli tidak otomatis dihapus. Salinan hasil dekripsi berada di luar perlindungan brankas.', 9, color=MUTED, bg=BG, wraplength=710, justify='left').pack(anchor='w', pady=(8,0))
        self.refresh()

    def refresh(self):
        self.rows.clear()
        self.tree.delete(*self.tree.get_children())
        good = bad = 0
        for p in self.vault.records():
            try:
                name, data = self.vault.read(p)
                size = f'{len(data)/1024:,.1f} KB'
                del data
                label, tags = 'Valid', ()
                good += 1
            except (VaultError, OSError):
                name, size, label, tags = 'Berkas tidak valid (' + p.stem[:8] + ')', '—', 'Gagal verifikasi', ('bad',)
                bad += 1
            iid = self.tree.insert('', 'end', values=(name,size,label), tags=tags)
            self.rows[iid] = p
        self.status.configure(text=f'{good} dokumen valid  •  {bad} gagal verifikasi' if good+bad else 'Belum ada dokumen. Klik Tambah dokumen untuk memulai.')

    def selected(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo('Pilih dokumen', 'Pilih satu dokumen pada tabel terlebih dahulu.', parent=self.root)
            return None
        return self.rows.get(sel[0])

    def add(self):
        path = filedialog.askopenfilename(parent=self.root, title='Pilih dokumen')
        if not path or not self.vault.unlocked: return
        try:
            start = time.perf_counter()
            self.vault.add(path)
            elapsed = (time.perf_counter()-start)*1000
            self.refresh()
            messagebox.showinfo('Berhasil', f'Dokumen berhasil dienkripsi dan disimpan.\nWaktu proses: {elapsed:.0f} ms\nFile asli tetap ada di lokasi semula.', parent=self.root)
        except (VaultError, OSError) as exc:
            messagebox.showerror('Gagal menyimpan', str(exc), parent=self.root)

    def export(self):
        p = self.selected()
        if not p: return
        try:
            name, data = self.vault.read(p)
            if not messagebox.askyesno('Dokumen valid', 'Verifikasi berhasil. Simpan salinan dokumen asli?\nSalinan ini tidak terenkripsi; simpan di tempat aman.', parent=self.root): return
            target = filedialog.asksaveasfilename(parent=self.root, initialfile=name, title='Simpan salinan dokumen')
            if not target or not self.vault.unlocked: return
            target = Path(target)
            if self.vault.folder.resolve() in (target.resolve(), *target.resolve().parents):
                raise VaultError('Simpan salinan di luar folder brankas.')
            atomic_write(target, data)
            messagebox.showinfo('Berhasil', 'Salinan dokumen berhasil disimpan. Buka dari lokasi yang dipilih.', parent=self.root)
        except (VaultError, OSError) as exc:
            messagebox.showerror('Dokumen gagal dibuka', str(exc), parent=self.root)

    def cipher(self):
        p = self.selected()
        if not p: return
        try:
            blob = read_bounded(p, MAX_BLOB)
            data = blob[HEADER.size:HEADER.size+128]
            dialog = tk.Toplevel(self.root)
            dialog.title('Bentuk dokumen terenkripsi')
            dialog.geometry('660x350')
            dialog.configure(bg=WHITE)
            self.text(dialog, 'Ciphertext (cuplikan dalam format heksadesimal)', 13, True).pack(anchor='w', padx=20, pady=(20,10))
            self.text(dialog, 'Nama fisik: '+p.name, 10, color=MUTED, wraplength=620).pack(anchor='w', padx=20)
            box = tk.Text(dialog, height=8, font=('Consolas', 11), wrap='word', bg='#edf2f7', fg=NAVY, relief='flat', padx=10, pady=10)
            box.pack(fill='both', expand=True, padx=20, pady=12)
            box.insert('1.0', '\n'.join(' '.join(f'{b:02x}' for b in data[i:i+16]) for i in range(0,len(data),16)))
            box.configure(state='disabled')
            self.button(dialog, 'Tutup', dialog.destroy).pack(pady=(0,15))
        except (VaultError, OSError) as exc:
            messagebox.showerror('Gagal', str(exc), parent=self.root)

    def backup(self):
        target = filedialog.asksaveasfilename(parent=self.root, defaultextension='.zip', initialfile=time.strftime('Cadangan_Brankas_%Y%m%d_%H%M%S.zip'), filetypes=[('ZIP','*.zip')])
        if not target or not self.vault.unlocked: return
        try:
            path = Path(target)
            if self.vault.folder.resolve() in (path.resolve(), *path.resolve().parents):
                raise VaultError('Pilih lokasi cadangan di luar folder brankas.')
            # Write to a temporary archive, then replace only when complete.
            import tempfile
            fd, temp = tempfile.mkstemp(dir=path.parent, suffix='.tmp'); os.close(fd)
            try:
                with zipfile.ZipFile(temp, 'w', compression=zipfile.ZIP_STORED) as z:
                    for p in [self.vault.marker, *self.vault.records()]: z.write(p, p.name)
                os.replace(temp, path)
            finally:
                Path(temp).unlink(missing_ok=True)
            messagebox.showinfo('Cadangan selesai', 'Hanya berkas terenkripsi yang dicadangkan. Simpan di media terpisah dan jangan timpa cadangan lama.', parent=self.root)
        except (VaultError, OSError) as exc:
            messagebox.showerror('Gagal mencadangkan', str(exc), parent=self.root)

    def lock(self):
        self.vault.lock()
        self.screen_lock()

if __name__ == '__main__':
    root = tk.Tk()
    App(root)
    root.mainloop()
