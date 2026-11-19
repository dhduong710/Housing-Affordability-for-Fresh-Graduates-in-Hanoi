"""Generate reproducible QA metrics and balanced, clearly pending review queues."""

import random
from collections import defaultdict

from .common import write_csv


def qa_queue(housing, salary, policy, report_dir):
    queue = []
    for dataset, rows, id_key in [('housing', housing, 'listing_id'), ('salary', salary, 'job_id')]:
        rng = random.Random(policy['random_seed'])
        strata = defaultdict(list)
        for row in rows:
            stratum = row['primary_reason']
            if dataset == 'salary' and row.get('needs_review') and row['status'] == 'accepted':
                stratum = 'retained_warning:' + row['review_flags'].split(';')[0]
            strata[stratum].append(row)
        chosen = []
        for key in sorted(strata):
            chosen.append((rng.choice(strata[key]), 'reason:' + key))
        # Policy sample size is a minimum when there are more reason strata.
        identifiers = {r['input_row'] for r, _ in chosen}
        pool = [r for r in rows if r['input_row'] not in identifiers]
        chosen += [(r, 'seeded_random') for r in rng.sample(pool, min(len(pool), max(0, policy['manual_qa_sample_per_dataset'] - len(chosen))))]
        for row, sampling in chosen:
            queue.append({'dataset': dataset, 'input_row': row['input_row'], 'record_id': row['record_id'],
                          'source_id': row[id_key], 'source_url': row['source_url'],
                          'sampling_basis': sampling, 'status': row['status'], 'reason_codes': row['reason_codes'],
                          'title': row.get('title', row.get('job_title')), 'review_status': 'pending',
                          'evidence_scope': '', 'reviewer': '', 'checked_at': '', 'notes': ''})
    fields = ['dataset', 'input_row', 'record_id', 'source_id', 'source_url', 'sampling_basis',
              'status', 'reason_codes', 'title', 'review_status', 'evidence_scope', 'reviewer', 'checked_at', 'notes']
    write_csv(report_dir / 'manual_qa_queue.csv', queue, fields)
    return {'housing': sum(r['dataset'] == 'housing' for r in queue),
            'salary': sum(r['dataset'] == 'salary' for r in queue), 'review_status': 'pending',
            'note': 'Sampling is not manual verification. Complete source checks in a separate reviewed copy; generated queue is replaced on rerun.'}


def markdown(report):
    lines = ['# Báo cáo chất lượng và tích hợp dữ liệu', '',
             'Phạm vi: snapshot housing và jobs được cung cấp. Ngân hàng, thuê nhà và giả định tài chính chưa được cung cấp. Không tạo dữ liệu thay thế.', '',
             'Kết quả là kiểm tra tự động trên snapshot; chưa xác nhận tin đăng ngoài đời, tính đại diện thị trường hoặc hoàn tất QA thủ công tại nguồn.', '',
             '## Đối soát số dòng', '',
             '| Dataset | Raw | Accepted | Review | Excluded | Tỷ lệ accepted |',
             '|---|---:|---:|---:|---:|---:|']
    for name in ['housing', 'salary']:
        part = report[name]
        counts = part['status_counts']
        total = part['before']['rows']
        accepted = counts.get('accepted', 0)
        lines.append(f"| {name} | {total:,} | {accepted:,} | {counts.get('review', 0):,} | {counts.get('excluded', 0):,} | {accepted / total:.2%} |" if total else f'| {name} | 0 | 0 | 0 | 0 | n/a |')
    lines += ['', 'Mỗi dòng raw xuất hiện đúng một lần trong annotated. Clean chỉ gồm accepted; withheld gồm review và excluded. Primary reason không chồng lấn; quality flags có thể chồng lấn.', '',
              '## Chính sách', '',
              '- Salary v2 chỉ loại dòng có is_hanoi=false hoặc không có nhãn lương số. Nhãn 0, ngoại tệ, giờ/ngày hoặc chưa parse được vẫn được giữ có cờ.',
              '- Giữ mọi mức kinh nghiệm. is_entry_level/is_initial_year_reference chỉ là nhãn tham chiếu 0–12 tháng, không phải bộ lọc.',
              '- Địa điểm chưa rõ được giữ kèm unknown_location. Chỉ is_hanoi=true mới xác nhận nhãn nguồn có Hà Nội. Không coi toàn bộ salary_clean là đã xác nhận ở Hà Nội.',
              '- USD, ngày/giờ vẫn ở salary_clean, giữ nguyên currency/period; các cột VND/tháng trống khi chưa có cơ sở quy đổi. Lương năm VND chia 12.',
              '- Kỳ tháng không ghi trên nguồn được giả định theo cấu hình và có cột salary_period_basis. Midpoint chỉ tạo khi đủ hai cận; không phải lương thực nhận.',
              '- Missing đặc trưng được giữ thiếu. Không điền giá/lương không quan sát được.',
              '- Giá/m² ngoài [10, 500] triệu hoặc diện tích >500 m² chuyển review, không bị xác nhận là sai. Đây là ngưỡng QA do module đề xuất, không phải chân lý thị trường.',
              '- Housing nghi trùng/mâu thuẫn chuyển review. Salary giữ cả dòng có cảnh báo và exact duplicate, chỉ gắn needs_review/review_flags. Không dùng QA warnings làm bộ lọc salary.',
              '- Tên địa danh chỉ chuẩn hóa biểu diễn, không quy đổi địa giới. Industry chưa quan sát = unknown; occupation_group chỉ là gợi ý từ từ khóa chức danh.', '',
              '## Kết quả theo dataset']
    for name in ['housing', 'salary']:
        p = report[name]
        lines += ['', '### ' + name, '', '| Primary reason | Số dòng |', '|---|---:|']
        lines += [f'| {key} | {count:,} |' for key, count in sorted(p['primary_reasons'].items(), key=lambda x: (-x[1], x[0]))]
        lines += ['', 'Cờ chất lượng dưới đây có thể chồng lấn:', '', '| Flag | Số dòng |', '|---|---:|']
        lines += [f'| {key} | {count:,} |' for key, count in sorted(p['flag_counts_overlapping'].items())]
        lines += ['', 'Missingness sau chuẩn hóa tính trên toàn bộ annotated:', '',
                  '| Trường | Số thiếu | Tỷ lệ thiếu |', '|---|---:|---:|']
        total = p['after_all']['rows']
        lines += [f'| {key} | {count:,} | {count / total:.2%} |' if total else f'| {key} | 0 | n/a |' for key, count in p['after_all']['missing'].items() if count]
        lines += ['', 'Giữ lại theo nhóm địa bàn/nguồn:', '', '| Nhóm | Raw | Accepted | Review | Excluded | Tỷ lệ giữ |', '|---|---:|---:|---:|---:|---:|']
        lines += [f"| {key} | {v['raw']:,} | {v['accepted']:,} | {v['review']:,} | {v['excluded']:,} | {v['retention_rate']:.2%} |" for key, v in p['coverage'].items()]
    funnel = report['salary']['selection_funnel']
    lines += ['', '## Funnel salary không cộng trùng', '',
              '| Bước | Số dòng |', '|---|---:|',
              f"| Raw | {funnel['raw']:,} |",
              f"| Loại xác định ngoài Hà Nội | {funnel['excluded_known_outside_hanoi']:,} |",
              f"| Loại thiếu nhãn lương sau bước địa điểm | {funnel['excluded_missing_salary_label_after_location']:,} |",
              f"| Giữ lại | {funnel['retained']:,} |", '',
              'Salary accepted nghĩa là được giữ theo đúng hai tiêu chí, không phải mọi cảnh báo đã được giải quyết.', '',
              f"- Địa điểm trong tập giữ lại: {report['salary']['retained_location']}.",
              f"- Tiền tệ trong tập giữ lại: {report['salary']['retained_currency']}.",
              f"- Kỳ lương trong tập giữ lại: {report['salary']['retained_period']}.",
              f"- Dòng giữ lại có needs_review: {report['salary']['retained_needs_review']:,}.",
              f"- Dòng giữ lại có tham chiếu năm đầu: {report['salary']['retained_initial_year_reference']:,}.", '',
              '| Kinh nghiệm nguồn ghi trong tập giữ | Số dòng |', '|---|---:|']
    lines += [f'| {key} | {value:,} |' for key, value in sorted(report['salary']['retained_experience'].items())]
    lines += ['', '## Tích hợp detail', '',
              f"Ghép {report['housing']['detail_integration']['joined_ids']} ID detail; số dòng housing trước/sau không đổi. Chỉ điền phòng thiếu từ detail khi có giá trị; mâu thuẫn card/detail chuyển review. Không có timestamp riêng của detail trong snapshot.", '',
              '## Kiểm tra và giới hạn bàn giao', '',
              f"- Validation file đã xuất: {'PASS' if report['validation']['passed'] else 'FAIL'}.",
              f"- Queue kiểm tra mẫu: housing {report['manual_qa']['housing']} dòng, salary {report['manual_qa']['salary']} dòng; trạng thái pending.",
              '- Industry thực, base/total và net/gross chưa được nguồn cung cấp đầy đủ; không suy diễn thành sự thật.',
              '- Dữ liệu chỉ có một nguồn cho mỗi nhánh và khoảng thời gian ngắn. Không suy ra tăng trưởng từ snapshot này.',
              '- Bàn giao kỹ thuật có thể thực hiện cùng các giới hạn và queue; nghiệm thu chất lượng thực tế còn phụ thuộc kiểm tra nguồn của người thu thập.',
              '- Chi tiết hash input, policy/code và output nằm trong quality_report.json. Báo cáo số đếm và missingness trước/sau đầy đủ nằm trong JSON.', '']
    return '\n'.join(lines)

