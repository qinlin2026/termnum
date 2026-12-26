// termnum_fmt Rust格式化库 给Python用ctypes调

use std::ffi::CString;
use std::os::raw::c_char;

#[no_mangle]
pub extern "C" fn fmt_hex(v: i64) -> *mut c_char {
    let s = format!("0x{:X}", v as u64);
    CString::new(s).unwrap().into_raw()
}

#[no_mangle]
pub extern "C" fn fmt_bin(v: i64) -> *mut c_char {
    let s = format!("{:032b}", (v as u64) & 0xFFFF_FFFF);
    CString::new(s).unwrap().into_raw()
}

#[no_mangle]
pub extern "C" fn fmt_i64(v: i64) -> *mut c_char {
    let s = format!("{}", v);
    CString::new(s).unwrap().into_raw()
}

#[no_mangle]
pub extern "C" fn free_str(p: *mut c_char) {
    if !p.is_null() {
        unsafe { drop(CString::from_raw(p)); }
    }
}
