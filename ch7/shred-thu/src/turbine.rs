//! Cụm nút giả lập tất định cho các ví dụ Turbine: mỗi nút một khóa, một địa chỉ TVU riêng và
//! một `ClusterNodes<RetransmitStage>` dựng bằng `new_cluster_nodes` của Agave.
use {
    rand::SeedableRng,
    rand_chacha::ChaCha8Rng,
    solana_cluster_type::ClusterType,
    solana_gossip::{
        cluster_info::ClusterInfo,
        contact_info::{ContactInfo, Protocol},
        crds::GossipRoute,
        crds_data::CrdsData,
        crds_value::CrdsValue,
        weighted_shuffle::WeightedShuffle,
    },
    solana_keypair::Keypair,
    solana_ledger::shred::ShredId,
    solana_net_utils::SocketAddrSpace,
    solana_pubkey::Pubkey,
    solana_signer::Signer,
    solana_turbine::{cluster_nodes::{ClusterNodes, new_cluster_nodes}, retransmit_stage::RetransmitStage},
    std::{collections::HashMap, net::{Ipv4Addr, SocketAddr}, sync::Arc},
};

const DONG_HO: u64 = 1_700_000_000_000;

pub struct Cum {
    /// Khóa của từng nút theo số hiệu (0 là lãnh đạo).
    pub khoa: Vec<Arc<Keypair>>,
    pub co_phan: HashMap<Pubkey, u64>,
    /// Số hiệu nút xếp theo (cổ phần, pubkey) giảm dần, như `sort_and_dedup_nodes`.
    pub da_sap: Vec<usize>,
}

fn khoa_so(i: usize) -> Keypair {
    let mut hat = [0u8; 32];
    hat[..8].copy_from_slice(&(i as u64 + 1).to_le_bytes());
    hat[31] = 0x77;
    Keypair::new_from_array(hat)
}

fn dia_chi(i: usize) -> SocketAddr {
    // Mỗi nút một địa chỉ IP riêng (quy tắc một nút mỗi IP, cluster_nodes.rs:404).
    SocketAddr::from((Ipv4Addr::new(10, (i >> 16) as u8, (i >> 8) as u8, i as u8), 8001))
}

fn thong_tin(k: &Keypair, i: usize) -> ContactInfo {
    let mut n = ContactInfo::new(k.pubkey(), DONG_HO, 0);
    n.set_gossip((Ipv4Addr::new(10, (i >> 16) as u8, (i >> 8) as u8, i as u8), 8000)).unwrap();
    n.set_tvu(Protocol::UDP, dia_chi(i)).unwrap();
    n
}

impl Cum {
    pub fn moi(co_phan: &[u64]) -> Self {
        let khoa: Vec<Arc<Keypair>> = (0..co_phan.len()).map(|i| Arc::new(khoa_so(i))).collect();
        let mut da_sap: Vec<usize> = (0..khoa.len()).collect();
        da_sap.sort_unstable_by(|&a, &b| (co_phan[b], khoa[b].pubkey()).cmp(&(co_phan[a], khoa[a].pubkey())));
        let co_phan = khoa.iter().zip(co_phan).map(|(k, &c)| (k.pubkey(), c)).collect();
        Self { khoa, co_phan, da_sap }
    }

    /// `ClusterNodes<RetransmitStage>` của nút `i`: bảng gossip chứa ContactInfo của mọi nút.
    pub fn cay_cua(&self, i: usize) -> ClusterNodes<RetransmitStage> {
        let ci = ClusterInfo::new(thong_tin(&self.khoa[i], i), self.khoa[i].clone(), SocketAddrSpace::Unspecified);
        {
            let mut crds = ci.gossip.crds.write();
            for (j, k) in self.khoa.iter().enumerate() {
                if j != i {
                    let gt = CrdsValue::new(CrdsData::from(thong_tin(k, j)), k);
                    crds.insert(gt, DONG_HO, GossipRoute::LocalMessage).unwrap();
                }
            }
        }
        new_cluster_nodes::<RetransmitStage>(&ci, ClusterType::MainnetBeta, &self.co_phan)
    }

    /// Dãy đã xáo trộn (số hiệu nút) của một shred: bỏ lãnh đạo, xáo trộn có trọng số bằng
    /// ChaCha8 với hạt giống `ShredId::seed(leader)`.
    pub fn day(&self, shred: &ShredId) -> Vec<usize> {
        let lanh_dao = self.khoa[0].pubkey();
        let mut xt = WeightedShuffle::new("vi-du", self.da_sap.iter().map(|&i| self.co_phan[&self.khoa[i].pubkey()]));
        xt.remove_index(self.da_sap.iter().position(|&i| i == 0).unwrap());
        let mut rng = ChaCha8Rng::from_seed(shred.seed(&lanh_dao));
        xt.shuffle(&mut rng).map(|k| self.da_sap[k]).collect()
    }
}

/// Số hiệu nút suy từ địa chỉ TVU 10.a.b.c.
pub fn so_hieu(a: &SocketAddr) -> usize {
    let SocketAddr::V4(a) = a else { unreachable!() };
    let o = a.ip().octets();
    (usize::from(o[1]) << 16) | (usize::from(o[2]) << 8) | usize::from(o[3])
}


/// Vị trí các nút con của từng vị trí trong dãy `day`, và root_distance, lấy từ
/// `ClusterNodes::get_retransmit_addrs` của từng nút.
pub fn cay_con(cum: &Cum, cay: &[ClusterNodes<RetransmitStage>], shred: &ShredId, do_rong: usize) -> Vec<(u8, Vec<usize>)> {
    let lanh_dao = cum.khoa[0].pubkey();
    let day = cum.day(shred);
    day.iter()
        .map(|&nut| {
            let (kc, con) = cay[nut].get_retransmit_addrs(&lanh_dao, shred, do_rong, &SocketAddrSpace::Unspecified).unwrap();
            (kc, con.iter().map(|c| day.iter().position(|x| *x == so_hieu(c)).unwrap()).collect())
        })
        .collect()
}
