//! Chương 7: in các hằng kích thước shred từ chính crate của Agave v4.5.0.
use {
    agave_shred_wire_format::{
        constants::*,
        kind::{Code, Data, ShredLayout},
    },
    solana_ledger::shred,
    solana_packet::PACKET_DATA_SIZE,
};

fn main() {
    println!("== hang so tu crate agave-shred-wire-format (shred/wire-format/src/constants.rs)");
    println!("PACKET_DATA_SIZE (solana-packet)        = {PACKET_DATA_SIZE}");
    println!("SIZE_OF_NONCE                           = {SIZE_OF_NONCE}");
    println!("SIZE_OF_SIGNATURE                       = {SIZE_OF_SIGNATURE}");
    println!("SIZE_OF_COMMON_HEADER                   = {SIZE_OF_COMMON_HEADER}");
    println!("SIZE_OF_DATA_HEADER                     = {SIZE_OF_DATA_HEADER}");
    println!("SIZE_OF_CODE_HEADER                     = {SIZE_OF_CODE_HEADER}");
    println!("SIZE_OF_MERKLE_ROOT                     = {SIZE_OF_MERKLE_ROOT}");
    println!("SIZE_OF_MERKLE_PROOF_ENTRY              = {SIZE_OF_MERKLE_PROOF_ENTRY}");
    println!("MERKLE_PROOF_ENTRIES                    = {MERKLE_PROOF_ENTRIES}");
    println!("SIZE_OF_MERKLE_PROOF                    = {SIZE_OF_MERKLE_PROOF}");
    println!("SIZE_OF_TRAILER                         = {SIZE_OF_TRAILER}");
    println!("SIZE_OF_TRAILER_RESIGNED                = {SIZE_OF_TRAILER_RESIGNED}");
    println!("DATA_SHREDS / CODE_SHREDS / SHARDS      = {DATA_SHREDS} / {CODE_SHREDS} / {SHARDS}");
    println!("SIZE_OF_DATA_PAYLOAD                    = {SIZE_OF_DATA_PAYLOAD}");
    println!("SIZE_OF_CODE_PAYLOAD                    = {SIZE_OF_CODE_PAYLOAD}");
    println!("Data::SIZE_OF_HEADERS / Code::          = {} / {}", Data::SIZE_OF_HEADERS, Code::SIZE_OF_HEADERS);
    println!("Data::SIZE_OF_BODY / Code::             = {} / {}", Data::SIZE_OF_BODY, Code::SIZE_OF_BODY);
    println!("Data::SIZE_OF_BODY_RESIGNED / Code::    = {} / {}", Data::SIZE_OF_BODY_RESIGNED, Code::SIZE_OF_BODY_RESIGNED);
    println!("Data::ERASURE_SHARD_START / Code::      = {} / {}", Data::ERASURE_SHARD_START, Code::ERASURE_SHARD_START);
    println!();
    println!("== offset cua tung truong");
    println!("OFFSET_OF_VARIANT        = {OFFSET_OF_VARIANT}");
    println!("OFFSET_OF_SLOT           = {OFFSET_OF_SLOT}");
    println!("OFFSET_OF_INDEX          = {OFFSET_OF_INDEX}");
    println!("OFFSET_OF_VERSION        = {OFFSET_OF_VERSION}");
    println!("OFFSET_OF_FEC_SET_INDEX  = {OFFSET_OF_FEC_SET_INDEX}");
    println!("OFFSET_OF_PARENT_OFFSET  = {OFFSET_OF_PARENT_OFFSET}   (data)");
    println!("OFFSET_OF_FLAGS          = {OFFSET_OF_FLAGS}   (data)");
    println!("OFFSET_OF_DATA_SIZE      = {OFFSET_OF_DATA_SIZE}   (data)");
    println!("OFFSET_OF_NUM_DATA_SHREDS= {OFFSET_OF_NUM_DATA_SHREDS}   (code)");
    println!("OFFSET_OF_NUM_CODE_SHREDS= {OFFSET_OF_NUM_CODE_SHREDS}   (code)");
    println!("OFFSET_OF_POSITION       = {OFFSET_OF_POSITION}   (code)");
    println!();
    println!("== cac vung cua payload (sections_with_proof_entries, [dau, cuoi) va do dai)");
    for (ten, s) in [
        ("data, proof 6", sections_with_proof_entries::<Data>(6, false).unwrap()),
        ("code, proof 6", sections_with_proof_entries::<Code>(6, false).unwrap()),
        ("data, proof 6, resigned", sections_with_proof_entries::<Data>(6, true).unwrap()),
        ("code, proof 6, resigned", sections_with_proof_entries::<Code>(6, true).unwrap()),
    ] {
        println!("-- {ten}");
        let in_vung = |t: &str, v: Section| println!("   {t:<24} [{:>4}, {:>4})  {:>4} byte", v.start, v.end, v.len());
        in_vung("signature", s.signature);
        in_vung("headers", s.headers);
        in_vung("body", s.body);
        in_vung("chained_merkle_root", s.chained_merkle_root);
        in_vung("merkle_proof", s.merkle_proof);
        if let Some(v) = s.retransmitter_signature {
            in_vung("retransmitter_signature", v);
        }
        in_vung("merkle_leaf (vung bam)", s.merkle_leaf);
        in_vung("erasure_shard (vung RS)", s.erasure_shard);
    }
    println!("proof 15 (toi da cua 4 bit): data = {:?}", sections_with_proof_entries::<Data>(15, false).map(|s| s.body.len()));
    println!();
    println!("== hang so tu crate solana-ledger (ledger/src/shred.rs, shred/filter.rs, shred/merkle_tree.rs)");
    println!("DATA_SHREDS_PER_FEC_BLOCK               = {}", shred::DATA_SHREDS_PER_FEC_BLOCK);
    println!("CODING_SHREDS_PER_FEC_BLOCK             = {}", shred::CODING_SHREDS_PER_FEC_BLOCK);
    println!("SHREDS_PER_FEC_BLOCK                    = {}", shred::SHREDS_PER_FEC_BLOCK);
    println!("SIZE_OF_DATA_SHRED_HEADERS              = {}", shred::SIZE_OF_DATA_SHRED_HEADERS);
    println!("MAX_DATA_SHREDS_PER_SLOT                = {}", shred::MAX_DATA_SHREDS_PER_SLOT);
    println!("MAX_CODE_SHREDS_PER_SLOT                = {}", shred::MAX_CODE_SHREDS_PER_SLOT);
    println!("MAX_FEC_SETS_PER_SLOT                   = {}", shred::MAX_FEC_SETS_PER_SLOT);
    println!("get_data_shred_bytes_per_batch_typical()= {}", shred::get_data_shred_bytes_per_batch_typical());
    println!("ShredData::capacity(6, false)           = {:?}", shred::ShredData::capacity(6, false).unwrap());
    println!("ShredData::capacity(6, true)            = {:?}", shred::ShredData::capacity(6, true).unwrap());
    println!("ShredCode::capacity(6, false)           = {:?}", shred::ShredCode::capacity(6, false).unwrap());
    println!("PROOF_ENTRIES_FOR_32_32_BATCH           = {}", shred::merkle_tree::PROOF_ENTRIES_FOR_32_32_BATCH);
    println!("get_proof_size(64) / (4) / (3)          = {} / {} / {}", shred::merkle_tree::get_proof_size(64), shred::merkle_tree::get_proof_size(4), shred::merkle_tree::get_proof_size(3));
    println!("get_merkle_tree_size(64) / (4) / (3)    = {} / {} / {}", shred::merkle_tree::get_merkle_tree_size(64), shred::merkle_tree::get_merkle_tree_size(4), shred::merkle_tree::get_merkle_tree_size(3));
    println!("MAX_SHRED_SLOT_DISTANCE_FROM_ROOT       = {}", shred::filter::MAX_SHRED_SLOT_DISTANCE_FROM_ROOT);
    println!("RETRANSMIT_SHRED_BATCH_SIZE             = {}", shred::filter::RETRANSMIT_SHRED_BATCH_SIZE);
    println!("ShredType::Data / Code (byte trong hat giong Turbine) = {:#04x} / {:#04x}", u8::from(shred::ShredType::Data), u8::from(shred::ShredType::Code));
    println!();
    println!("== phep tinh doi chieu");
    println!("64 + 19 + 5 + 963 + 32 + 120            = {}", 64 + 19 + 5 + 963 + 32 + 120);
    println!("64 + 19 + 6 + 987 + 32 + 120            = {}", 64 + 19 + 6 + 987 + 32 + 120);
    println!("32 x 963                                = {}", 32 * 963);
    println!("32 x 1203 + 32 x 1228 (byte mot nhom)  = {}", 32 * 1203 + 32 * 1228);
    println!("ghi chu: DATA_PLANE_FANOUT = 200 va MAX_NUM_TURBINE_HOPS = 4 (turbine/src/cluster_nodes.rs:46-47) la pub(crate),");
    println!("         khong doc duoc tu ngoai crate; vi du turbine_agave truyen do rong qua tham so fanout.");
}
